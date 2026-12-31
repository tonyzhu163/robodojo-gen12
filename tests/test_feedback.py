"""Test fresh-view instrumentation on small buffers, without simulator data."""
import copy
from pathlib import Path
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import feedback as f


class CameraUse(unittest.TestCase):
    def test_alias_and_direct_access(self):
        camera = f.Camera()
        raw = cv2.cvtColor
        convert = camera.load(compile(
            'import cv2 as c\nconvert=c.cvtColor\ndef policy(x):return convert(x,c.COLOR_RGB2GRAY)',
            '<test>','exec'))
        data = np.arange(36,dtype=np.uint8).reshape(3,4,3)
        camera.begin(data)
        np.testing.assert_array_equal(convert(data),raw(data,cv2.COLOR_RGB2GRAY))
        self.assertIs(cv2.cvtColor,raw)
        self.assertEqual(camera.reads,{'cvtColor'})
        camera.begin(data.copy())
        convert(data)
        self.assertFalse(camera.reads)
        self.assertIs(camera.error,cv2.error)

    def test_crop_is_an_input_and_copy_is_not(self):
        camera = f.Camera()
        image = np.arange(72,dtype=np.uint8).reshape(4,6,3)
        crop = image[1:3,2:5]
        camera.begin(image)
        camera.absdiff(crop.copy(),crop.copy())
        self.assertFalse(camera.reads)
        camera.absdiff(crop.copy(),crop)
        self.assertEqual(camera.reads,{'absdiff'})
        camera.begin(image)
        camera.subtract(src1=crop,src2=crop.copy())
        self.assertEqual(camera.reads,{'subtract'})
        # A destination array alone is not a source.
        camera.begin(image)
        camera.absdiff(image.copy(),image.copy(),image)
        self.assertFalse(camera.reads)

    def test_nested_array_access_is_local_and_reversible(self):
        before = [sys.monitoring.get_tool(i) for i in range(6)]
        code = compile('def policy(x): return x[1:].astype(int),x.max(),x.mean()',
                       '<test>','exec')
        camera = f.Camera()
        run = camera.load(code)
        x = np.ones((5,5,3),np.uint8)
        with self.assertRaisesRegex(RuntimeError,'test'):
            with f.array_methods([code],[camera]):
                camera.begin(x)
                run(x.copy())
                self.assertFalse(camera.reads)
                other = x.max()
                self.assertFalse(camera.reads)
                run(x)
                self.assertEqual(camera.reads,{'ndarray.astype','ndarray.mean','ndarray.max'})
                raise RuntimeError('test')
        self.assertEqual([sys.monitoring.get_tool(i) for i in range(6)],before)
        camera.begin(x)
        run(x)
        self.assertFalse(camera.reads)

    def test_variadic_method_alias(self):
        codes = [compile(s,'<test>','exec') for s in (
            'def policy(x): return x.min(1),x.max(0)',
            'low=lambda a,*b:a.min(*b)\nhigh=lambda a,*b:a.max(*b)\n'
            'def policy(x): return low(x,1),high(x,0)')]
        cameras = [f.Camera(),f.Camera()]
        x = np.ones((4,5,3),np.uint8)
        with f.array_methods(codes,cameras):
            for camera,code in zip(cameras,codes,strict=True):
                run = camera.load(code)
                camera.begin(x)
                run(x)
                self.assertEqual(camera.reads,{'ndarray.min','ndarray.max'})

    def test_once_per_call(self):
        events = [[],['cvtColor'],[],['absdiff','GaussianBlur'],['Canny']]
        c = f.counts(events,9)
        self.assertEqual((c['first'],c['initial'],c['eligible'],c['later_calls'],
                          c['later_reads'],c['with_later']),(0,1,1,3,2,1))
        self.assertEqual((c['opencv'],c['with_opencv']),(2,1))
        extra = f.counts([[],[],['ndarray.astype'],['ndarray.max','cvtColor']],1)
        self.assertEqual((extra['later_reads'],extra['opencv']),(2,1))
        self.assertEqual(f.counts(events[:2],5)['eligible'],0)
        self.assertEqual(f.counts(events[:1],3)['second'],0)
        self.assertEqual(f.counts(events[:3],8)['with_later'],0)

    def test_evidence(self):
        source = (f.ROOT/'reference/final.py').read_bytes()
        data = f.replay.parse((f.ROOT/'docs/feedback.json').read_bytes())
        total = f.verify(data,source)
        self.assertEqual(total['calls'],17269)
        self.assertEqual(total['rows'],311206)
        self.assertIn('**Total**',f.table(data['per_task']))
        with self.assertRaises(ValueError):
            f.verify(data,source+b' ')
        for key,value in [('later_reads',10**6),('first',1),('eligible',-1),
                          ('with_later',False),('calls',0),('later_calls',None),('opencv',999)]:
            bad = copy.deepcopy(data)
            bad['per_task']['push_T'][key] = value
            with self.subTest(key=key),self.assertRaises(ValueError):
                f.verify(bad,source)


if __name__=='__main__':
    unittest.main()
