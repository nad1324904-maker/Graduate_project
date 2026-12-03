"""Camera/file adapter for the one-board flow. GPIO is not configured implicitly."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.align import align_to_reference, board_mask, board_segmentation
from core.check_presence import board_color_stats, check_presence, check_presence_edges, nonboard_map
from core.check_orientation import inspect_orientation, COLOR, LABEL
from inspection_pipeline.engine import run_cycle, StageResult


class SimulatedConveyor:
    def __init__(self):
        self.running = False

    def start(self):
        self.running = True

    def stop(self):
        self.running = False


class SimulatedSensor:
    def __init__(self, automatic):
        self.automatic = automatic

    def wait_for_board(self, timeout):
        if not self.automatic:
            input('Mo phong: nhan Enter khi bo da cham cam bien (Ctrl+C de huy): ')
        return True


ALIGN_FEATURE_KEYS = ('keypoints_ref', 'keypoints_new', 'matches', 'inliers', 'inlier_ratio',
                      'inlier_span', 'scale', 'feature_inliers', 'roi_matches', 'roi_inliers')
ALIGN_STAGE_KEYS = ('rotation_deg', 'coarse_score', 'ecc_corr', 'roi_candidate_score', 'coarse_error')


def alignment_summary(info, aligned):
    """Diagnostic copy of align_to_reference() info; never used for any decision."""
    info = info or {}
    method = info.get('method')
    fallback_from = info.get('fallback_from')
    attempt = info.get('fallback_attempt')
    if method == 'features_only':
        source = fallback_from or {}
        if source.get('coarse_error'):
            why = 'board_quad loi: ' + str(source['coarse_error'])
        elif source.get('coarse_score') is None:
            why = 'board_quad khong co ung vien'
        else:
            why = f"score board_quad {source['coarse_score']} < {source.get('min_coarse_score')}"
        fallback = dict(used=True, reason=why + ' -> SIFT truc tiep', detail=fallback_from)
    elif attempt is not None:
        fallback = dict(used=False, reason='da thu SIFT truc tiep nhung khong tot hon board_quad',
                        detail=attempt)
    elif method is None and fallback_from is not None:
        fallback = dict(used=True, reason='board_quad va SIFT truc tiep deu that bai',
                        detail=fallback_from)
    else:
        fallback = dict(used=False, reason=None, detail=None)
    return dict(ok=bool(info.get('ok')) and aligned is not None,
                score=info.get('score'),
                method=method,
                reason=info.get('reason'),
                aligned_image=aligned is not None,
                features={k: info[k] for k in ALIGN_FEATURE_KEYS if k in info},
                stages={k: info[k] for k in ALIGN_STAGE_KEYS if k in info},
                fallback=fallback)


class AssemblyInspector:
    def __init__(self, reference, config):
        self.ref = reference
        self.config = config
        self.components = config['components']
        self.aligned = None
        self.align_info = None
        self.align_H = None   # 30/11/2026: giu lai cho buoc kiem tra LED (chi luu, khong doi quyet dinh)
        self.presence_results = []
        self.orientation_results = []

    def presence(self, image):
        # P2 (23/11/2026): config chon cach tach bo; mac dinh "color" nhu cu.
        with board_segmentation(self.config.get('board_segmentation')):
            return self._presence(image)

    def _presence(self, image):
        # Keep the alignment configuration used by the verified raw-orientation runs.
        anchors = [c for c in self.components if c['type'] in ('ic','led7')]
        self.aligned, self.align_H, self.align_info = align_to_reference(self.ref, image, components=anchors)
        # P1 (13/11/2026): every presence branch keeps the alignment record for later analysis.
        diag = dict(align=self.align_info, alignment=alignment_summary(self.align_info, self.aligned))
        if self.aligned is None or not self.align_info.get('ok'):
            return StageResult('unknown', ['ALIGNMENT_UNCERTAIN'], diag)
        # 30/11/2026 toi: camera co dinh -> ti le phep can phai gan 1. Anh bo 4 TCP: tach bo that bai,
        # SIFT du phong cho ti le 1,40 (ROI R4 roi vao mep bo) ma van 'ok'. Chi bat khi profile khai bao.
        scale_range = self.config.get('align_scale_range')
        if scale_range and self.align_H is not None:
            scale = float(np.sqrt(abs(np.linalg.det(np.asarray(self.align_H)[:2, :2]))))
            diag['align_scale'] = round(scale, 3)
            if not float(scale_range[0]) <= scale <= float(scale_range[1]):
                return StageResult('unknown', ['ALIGNMENT_UNCERTAIN'], diag)
        mask = board_mask(self.ref, dilate=1)
        if mask is None:
            return StageResult('unknown', ['BOARD_MASK_UNCERTAIN'], dict(diag))
        if self.config.get('presence_mode') == 'edge_density':
            # Nguong theo profile (vd dataset_fixed cung anh sang); khong co thi dung mac dinh.
            thresholds = {k: float(self.config[c]) for k, c in (('missing_thr', 'edge_missing_thr'),
                                                                 ('present_thr', 'edge_present_thr'))
                          if c in self.config}
            self.presence_results, quality = check_presence_edges(self.ref, self.aligned, self.components,
                                                                  mask, **thresholds)
            return self._presence_verdict(diag, quality)
        quality = {}
        for label, img in (('reference',self.ref), ('inspection',self.aligned)):
            color = board_color_stats(img, mask)
            foreground = nonboard_map(img,mask)
            fraction = float(foreground[mask > 0].mean())
            quality[label] = dict(board_pixels=color['board_pixels'],
                                  background_samples=color['background_samples'],
                                  board_color_lab=color['median_ab'],
                                  nonboard_fraction=fraction)
        if any(q['background_samples'] <= 100 or q['nonboard_fraction'] >= .95 for q in quality.values()):
            return StageResult('unknown', ['PRESENCE_BACKGROUND_UNRELIABLE'],
                               dict(diag, quality=quality,
                                    reason='Adaptive board-color model cannot separate PCB surface reliably; cannot certify all components.'))
        self.presence_results = check_presence(self.ref,self.aligned,self.components)
        return self._presence_verdict(diag, quality)

    def _presence_verdict(self, diag, quality):
        questionable = [r['name'] for r in self.presence_results if r.get('uncertain') or r.get('note')]
        missing = [r['name'] for r in self.presence_results if not r['present'] and not r.get('note')]
        if missing:
            return StageResult('fail', ['MISSING_COMPONENT:'+name for name in missing],
                               dict(diag,results=self.presence_results,quality=quality,uncertain=questionable))
        if questionable:
            return StageResult('unknown', ['PRESENCE_UNCERTAIN:'+','.join(questionable)],
                               dict(diag,results=self.presence_results,quality=quality))
        return StageResult('pass', [],
                           dict(diag,results=self.presence_results,quality=quality))

    def orientation(self, image):
        components = [c for c in self.components if c['type'] in ('ic','led7')]
        self.orientation_results = inspect_orientation(self.ref,self.aligned,components,self.align_info)
        bad = [r['name'] for r in self.orientation_results if r['state']=='reversed']
        unsure = [r['name'] for r in self.orientation_results if r['state']=='unsure']
        state = 'fail' if bad else ('unknown' if unsure else 'pass')
        errors = ['REVERSED_COMPONENT:'+n for n in bad] + ['ORIENTATION_UNCERTAIN:'+n for n in unsure]
        return StageResult(state,errors,dict(results=self.orientation_results))

    def visualization(self, captured, result):
        vis = (self.aligned if self.aligned is not None else captured).copy()
        if self.aligned is not None:
            for r in self.presence_results:
                x,y,w,h = r['roi']
                col = (0,0,255) if not r['present'] else (0,180,0)
                cv2.rectangle(vis,(x,y),(x+w,y+h),col,2)
            for r in self.orientation_results:
                x,y,w,h = r['roi']
                cv2.rectangle(vis,(x,y),(x+w,y+h),COLOR[r['state']],3)
                cv2.putText(vis,r['name']+' '+LABEL[r['state']],(x,max(24,y-8)),
                            cv2.FONT_HERSHEY_SIMPLEX,.65,COLOR[r['state']],2)
        cv2.rectangle(vis,(0,0),(vis.shape[1],65),(0,0,0),-1)
        text = result['status']+' - ASSEMBLY ONLY'
        cv2.putText(vis,text,(15,43),cv2.FONT_HERSHEY_SIMPLEX,.9,(0,200,255),2)
        return vis


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--image',type=Path,help='Real saved photo; simulated camera capture')
    group.add_argument('--camera',help='Pi V4L2 device, e.g. /dev/video0; motor/sensor still simulated')
    ap.add_argument('--config',type=Path,default=ROOT/'inspection_pipeline/config_raw.json')
    ap.add_argument('--out',type=Path,required=True,help='New directory for one final result')
    ap.add_argument('--auto-trigger',action='store_true',help='Simulated sensor arrival without keyboard')
    ap.add_argument('--settle',type=float,default=3)
    a = ap.parse_args()
    cfg = json.loads(a.config.read_text(encoding='utf-8'))
    reference_path = (ROOT/cfg['reference']).resolve()
    raw_ref = cv2.imread(str(reference_path))
    if raw_ref is None:
        ap.error('Cannot read reference')
    ref = cv2.rotate(raw_ref,cv2.ROTATE_90_CLOCKWISE)
    if cfg['image_size'] != [ref.shape[1],ref.shape[0]]:
        ap.error('Reference dimensions differ from ROI configuration')
    names = [c['name'] for c in cfg['components']]
    if len(names) != len(set(names)) or set(names) != set(cfg['required_components']):
        ap.error('Component configuration does not cover the complete expected board')
    for c in cfg['components']:
        x,y,w,h = c['roi']
        if min(x,y)<0 or min(w,h)<4 or x+w>ref.shape[1] or y+h>ref.shape[0]:
            ap.error('Invalid ROI: '+c['name'])
    if not 0 <= a.settle <= 60:
        ap.error('Settling delay must be between 0 and 60 seconds')
    if a.image and cv2.imread(str(a.image)) is None:
        ap.error('Cannot read input photo')
    # Refuse an existing directory: no source or earlier result can be overwritten.
    a.out.mkdir(parents=True,exist_ok=False)
    inspector = AssemblyInspector(ref,cfg)
    captured = None

    def capture(folder):
        nonlocal captured
        if a.image:
            captured = cv2.imread(str(a.image))
        else:
            target = folder/'capture.jpg'
            subprocess.run(['fswebcam','-d',a.camera,'-p','MJPEG','-r','1920x1080',
                            '--fps','30','-D','2','-S','30','-F','1','--no-banner',
                            '--jpeg','95',str(target)],check=True,capture_output=True,timeout=30)
            captured = cv2.imread(str(target))
        if captured is None:
            raise RuntimeError('Capture failed')
        return cv2.rotate(captured,cv2.ROTATE_90_CLOCKWISE)

    try:
        result = run_cycle(SimulatedConveyor(),SimulatedSensor(a.auto_trigger),capture,
                           inspector,a.out,settle_seconds=a.settle)
    except KeyboardInterrupt:
        result = dict(status='UNKNOWN',errors=['CANCELLED'],conveyor_after_cycle='stopped',
                      scope='assembly_presence_and_orientation',electrical_test='not_performed')
    result.update(simulated_conveyor=True,simulated_sensor=True,
                  capture_mode='saved_real_photo' if a.image else 'usb_camera',
                  reference=str(reference_path),input=str(a.image) if a.image else a.camera)
    if captured is not None:
        vis = inspector.visualization(cv2.rotate(captured,cv2.ROTATE_90_CLOCKWISE),result)
        if not cv2.imwrite(str(a.out/'result.png'),vis):
            raise RuntimeError('Cannot save final image')
    final_path = a.out/'result.json'
    final_path.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=True))
    return {'PASS':0,'FAIL':1,'UNKNOWN':2}[result['status']]


if __name__ == '__main__':
    sys.exit(main())
