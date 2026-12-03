import inspect
from pathlib import Path
import cv2
import check_orientation as o
from align import align_to_reference

ref=cv2.imread('ffi/board.jpg')
comps=o.load_components('config.json',False)
images={'board':ref}
for name in ('board_ok','test','thieu_tro'):
    img=cv2.imread('ffi/'+name+('.png' if name=='thieu_tro' else '.jpg'))
    images[name]=align_to_reference(ref,img,components=comps)[0]
original=inspect.getsource(o._locate_body_h)
for value in (140,120,100,80):
    for kernel in (5,3):
        code=original.replace('(0, 0, 140)',f'(0, 0, {value})').replace('if 150 <','if 80 <').replace('np.ones((5, 5)','np.ones(('+str(kernel)+', '+str(kernel)+')')
        exec(code,o.__dict__)
        print('value',value,'kernel',kernel,flush=True)
        for name,img in images.items():
            for c in comps:
                if c['type']!='ic':continue
                b=o.locate_body(img,c['roi'])
                print(name,c['name'],b,flush=True)
                x,y,w,h=c['roi']
                tile=img[max(0,y-80):y+h+80,max(0,x-80):x+w+80].copy()
                if b:
                    cv2.rectangle(tile,(b[0]-x+80,b[1]-y+80),(b[2]-x+80,b[3]-y+80),(0,255,0),2)
                cv2.imwrite('ffi/verification/alignment_fix/body_'+name+'_'+c['name']+'_'+str(value)+'_'+str(kernel)+'.png',tile)
