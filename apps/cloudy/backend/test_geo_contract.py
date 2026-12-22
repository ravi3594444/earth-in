import json,unittest,base64
import numpy as np
from cloudy.geospatial.geo_contract import parse,mndwi,enc,InputError,water_result
def make(a,m,product='Sentinel-2-L2A',bands=None):
    return json.dumps(dict(product=product,bands=bands or ['B03','B11'],shape=list(m.shape),reflectance_f32le=enc(a.astype('<f4')),valid_u8=enc(m.astype('u1')))).encode()
class Contract(unittest.TestCase):
    def test_unknown_not_dry(self):
        a=np.array([[[.6,.1],[0,.7]],[[.1,.3],[0,.2]]],dtype='f4')
        r=mndwi(make(a,np.array([[1,1],[1,0]])))
        self.assertEqual((r['assessed_pixels'],r['water_pixels'],r['water_pct_of_assessed']),(2,1,50))
        self.assertEqual(list(np.frombuffer(base64.b64decode(r['water_mask_i8']),dtype='i1')),[1,0,-1,-1])
        self.assertIsNone(r['flood_confirmed'])
    def test_bad_product_or_shape(self):
        raw=make(np.ones((2,1,1)),np.ones((1,1)),product='Sentinel-2-L1C')
        with self.assertRaises(InputError):parse(raw,'mndwi')
        with self.assertRaises(InputError):parse(raw,'prithvi')
    def test_bad_mask_and_nonfinite(self):
        with self.assertRaises(InputError):parse(make(np.ones((2,1,1)),np.array([[2]])),'mndwi')
        with self.assertRaises(InputError):parse(make(np.array([[[np.nan]],[[.1]]]),np.ones((1,1))),'mndwi')
    def test_no_data_and_bad_fields(self):
        with self.assertRaises(InputError):parse(make(np.ones((2,1,1)),np.zeros((1,1))),'mndwi')
        with self.assertRaises(InputError):parse(b'{"url":"https://example.com"}','mndwi')
    def test_missing_water_is_not_zero(self):
        r=water_result(np.zeros((1,1)),np.zeros((1,1)), 'test','mndwi')
        self.assertIsNone(r['water_pct_of_assessed'])
if __name__=='__main__':
    unittest.main()
