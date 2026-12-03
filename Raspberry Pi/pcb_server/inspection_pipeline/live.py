"""Continuous camera preview, placement guide, stability gate, one final analysis."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import cv2

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from inspection_pipeline.run import AssemblyInspector
from inspection_pipeline.engine import inspect_assembly
from inspection_pipeline.stability import StabilityGate, board_in_guide, frame_quality, live_board_box


def analyze(frame, reference, config, folder, acquisition):
    """Receives an untouched copy of the frame that completed the stable interval."""
    inspector=AssemblyInspector(reference,config)
    image=cv2.rotate(frame,cv2.ROTATE_90_CLOCKWISE)
    if not cv2.imwrite(str(folder/'capture.png'),frame):
        raise RuntimeError('Cannot save capture')
    result=inspect_assembly(image,inspector)
    result.update(scope='assembly_presence_and_orientation',electrical_test='not_performed',
                  acquisition=acquisition,simulated_sensor=True,
                  sensor_mode='visual_placement',conveyor_control='not_connected')
    vis=inspector.visualization(image,result)
    if not cv2.imwrite(str(folder/'result.png'),vis):
        result['status']='UNKNOWN'
        result['errors'].append('RESULT_IMAGE_WRITE_ERROR')
    (folder/'result.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=True),flush=True)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--camera',default='/dev/video0' if sys.platform.startswith('linux') else '0')
    ap.add_argument('--capture-backend', choices=('opencv','fswebcam'),
                    default='fswebcam' if sys.platform.startswith('linux') else 'opencv',
                    help='Camera reader. Linux defaults to fswebcam because this USB camera times out in OpenCV V4L2.')
    ap.add_argument('--config',type=Path,default=ROOT/'inspection_pipeline/config_raw.json')
    ap.add_argument('--out',type=Path,required=True,help='New result directory')
    ap.add_argument('--stable-seconds',type=float,default=4)
    ap.add_argument('--guide',type=int,nargs=4,metavar=('X','Y','W','H'))
    ap.add_argument('--select-guide',action='store_true',help='Draw the placement rectangle on the first frame')
    ap.add_argument('--min-sharpness',type=float,default=20)
    a=ap.parse_args()
    gate=StabilityGate(a.stable_seconds)
    cfg=json.loads(a.config.read_text(encoding='utf-8'))
    raw=cv2.imread(str(ROOT/cfg['reference']))
    if raw is None:
        ap.error('Cannot read reference')
    reference=cv2.rotate(raw,cv2.ROTATE_90_CLOCKWISE)
    if cfg['image_size'] != [reference.shape[1],reference.shape[0]]:
        ap.error('Reference dimensions differ from configured ROIs')
    names=[c['name'] for c in cfg['components']]
    if len(names)!=len(set(names)) or set(names)!=set(cfg['required_components']):
        ap.error('Incomplete component configuration')
    if a.out.exists():
        ap.error('Output directory exists; choose a new --out')
    cap=None
    temporary=None
    if a.capture_backend == 'opencv':
        device=int(a.camera) if a.camera.isdigit() else a.camera
        cap=cv2.VideoCapture(device,cv2.CAP_V4L2) if sys.platform.startswith('linux') else cv2.VideoCapture(device)
        if not cap.isOpened():
            cap.release()
            ap.error('Cannot open camera; close other camera applications')
        cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*'MJPG'))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,1920)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT,1080)
        cap.set(cv2.CAP_PROP_FPS,30)
        cap.set(cv2.CAP_PROP_BUFFERSIZE,1)

        def read_frame():
            return cap.read()
    else:
        if not sys.platform.startswith('linux'):
            ap.error('fswebcam backend is available only on Linux')
        temporary=tempfile.TemporaryDirectory(prefix='pcb_live_')
        preview_path=Path(temporary.name)/'preview.jpg'

        def read_frame():
            # This is intentionally the same UVC/MJPEG capture path used by
            # run.py.  It avoids the OpenCV V4L2 read timeout observed on Pi.
            try:
                completed=subprocess.run([
                    'fswebcam','-d',a.camera,'-p','MJPEG','-r','1920x1080',
                    '--fps','30','-D','1','-S','1','-F','1','--no-banner',
                    '--jpeg','90',str(preview_path)],
                    capture_output=True,text=True,timeout=10)
            except FileNotFoundError:
                raise RuntimeError('fswebcam is not installed; run: sudo apt install -y fswebcam')
            if completed.returncode != 0:
                raise RuntimeError('fswebcam capture failed: '+completed.stderr.strip())
            frame=cv2.imread(str(preview_path))
            return frame is not None,frame
    pool=ThreadPoolExecutor(max_workers=1)
    future=None
    result=None
    try:
        ok,frame=read_frame()
        if not ok:
            raise RuntimeError('Cannot read camera')
        height,width=frame.shape[:2]
        if a.guide:
            guide=tuple(a.guide)
        elif a.select_guide:
            cv2.namedWindow('Select PCB guide',cv2.WINDOW_NORMAL)
            cv2.resizeWindow('Select PCB guide',1100,700)
            guide=tuple(int(v) for v in cv2.selectROI('Select PCB guide',frame,False,False))
            cv2.destroyWindow('Select PCB guide')
        else:
            box,_=live_board_box(raw)
            if box is None:
                raise ValueError('Cannot infer guide from reference; use --select-guide')
            guide=tuple(round(v*(width/raw.shape[1] if i%2==0 else height/raw.shape[0]))
                        for i,v in enumerate(box))
        x,y,w,h=guide
        if min(x,y)<0 or min(w,h)<30 or x+w>width or y+h>height:
            raise ValueError('Invalid guide rectangle')
        a.out.mkdir(parents=True,exist_ok=False)
        (a.out/'guide.json').write_text(json.dumps(dict(guide=guide,frame_size=[width,height],
                                                     stable_seconds=a.stable_seconds),indent=2),encoding='utf-8')
        cv2.namedWindow('PCB live - Q to quit',cv2.WINDOW_NORMAL)
        cv2.resizeWindow('PCB live - Q to quit',1100,700)
        warmup_end=time.monotonic()+2
        last_good=time.monotonic()
        frame_count=0
        message='WARMING UP'
        while True:
            ok,frame=read_frame()
            now=time.monotonic()
            if not ok:
                gate.reset()
                if now-last_good>2:
                    raise RuntimeError('Camera frames lost')
                if cv2.waitKey(1)&255 in (27,ord('q')):
                    break
                continue
            last_good=now
            frame_count+=1
            if frame.shape[:2]!=(height,width):
                raise RuntimeError('Camera resolution changed during acquisition')
            view=frame.copy()
            color=(0,200,255)
            if future is None:
                if now<warmup_end:
                    message='WARMING UP'
                else:
                    placed,box=board_in_guide(frame,guide)
                    quality_ok,quality=frame_quality(frame[y:y+h,x:x+w],a.min_sharpness)
                    stable=gate.update(frame[y:y+h,x:x+w],now,placed,quality_ok)
                    message=f"{stable['reason']} {stable['elapsed']:.1f}/{a.stable_seconds:.1f}s"
                    if placed and quality_ok:
                        color=(0,200,0)
                    if stable['ready']:
                        # Copy before drawing any overlay. Never reopen the camera for this capture.
                        frozen=frame.copy()
                        acquisition=dict(guide=guide,frame_size=[width,height],stability=stable,
                                         quality=quality,stable_seconds=a.stable_seconds,
                                         timestamp_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
                        future=pool.submit(analyze,frozen,reference,cfg,a.out,acquisition)
                        message='ANALYZING - CAMERA STAYS LIVE'
            elif not future.done():
                message='ANALYZING - CAMERA STAYS LIVE'
            else:
                if result is None:
                    result=future.result()
                message=result['status']+' - HOLD; Q TO QUIT (NO AUTO RESTART)'
                color={'PASS':(0,200,0),'FAIL':(0,0,255),'UNKNOWN':(0,200,255)}[result['status']]
            cv2.rectangle(view,(x,y),(x+w,y+h),color,3)
            cv2.rectangle(view,(0,0),(width,90),(0,0,0),-1)
            cv2.putText(view,message,(15,35),cv2.FONT_HERSHEY_SIMPLEX,.85,color,2)
            cv2.putText(view,'VISUAL SENSOR / MOTOR NOT CONNECTED - ASSEMBLY ONLY',
                        (15,72),cv2.FONT_HERSHEY_SIMPLEX,.65,(255,255,255),1)
            cv2.putText(view,f'FRAME {frame_count}',(width-180,72),
                        cv2.FONT_HERSHEY_SIMPLEX,.65,(255,255,255),1)
            cv2.imshow('PCB live - Q to quit',view)
            if cv2.waitKey(1)&255 in (27,ord('q')):
                break
    finally:
        if cap is not None:
            cap.release()
        if temporary is not None:
            temporary.cleanup()
        cv2.destroyAllWindows()
        pool.shutdown(wait=True)


if __name__=='__main__':
    main()
