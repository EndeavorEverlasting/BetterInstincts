import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from betterinstincts.mod_manager import assess, fingerprint_inventory, compare_reports, SCHEMA

A = 'a' * 64
B = 'b' * 64
C = 'c' * 64
CTX = dict(build='1.121.342.1030', platform='windows', packs=[], as_of='2026-12-09')
SOURCE = dict(source_url='https://example.org/release', observed_on='2026-12-08')

def release(mod, version, hashes, **kwargs):
    return dict(mod_id=mod, version=version, sha256=hashes, **SOURCE, **kwargs)

def item(name, digest, resources=(), truncated=False):
    return dict(path=name, kind='package', sha256=digest, issues=[], package_index=dict(resources=list(resources), truncated=truncated))

def report(items, releases, **ctx):
    return assess(dict(items=items), dict(schema=SCHEMA, releases=releases), **(CTX | ctx))

class ManagerTests(unittest.TestCase):
    def test_identification_and_update(self):
        r=report([item('a.package', A)], [release('mod','1',[A]),release('mod','2',[B],latest_observed=True)])
        self.assertEqual(r['releases'][0]['update'],'DIFFERENT_RELEASE_AVAILABLE')
        self.assertFalse(r['gameplay_certified'])
    def test_unknown_never_version_guessed(self):
        r=report([item('mod-v2.package', C)], [release('mod','2',[B])])
        self.assertEqual(r['unknown_files'],['mod-v2.package'])
        self.assertEqual(r['coexistence'],'REVIEW_REQUIRED')
    def test_partial_bundle(self):
        r=report([item('a.package', A)], [release('mod','1',[A,B])])
        self.assertEqual(r['partial_releases'],[dict(mod_id='mod',version='1')])
    def test_duplicate_and_ambiguous(self):
        r=report([item('a.package', A),item('copy.package', A)], [release('mod','1',[A])])
        self.assertEqual(r['releases'][0]['identity'],'AMBIGUOUS')
        self.assertEqual(len(r['unknown_files']),2)
    def test_overlap_and_truncation(self):
        tgi=dict(type='1',group='2',instance='3')
        r=report([item('a.package', A,[tgi]),item('b.package', B,[tgi],True)],[])
        self.assertTrue(r['inventory_incomplete'])
        self.assertEqual(len(r['resource_overlap_candidates']),1)
    def test_dependency_and_exact_patch(self):
        claim=dict(build=CTX['build'],platform='windows',packs=[],status='compatible',**SOURCE)
        row=release('mod','1',[A],requires=[dict(mod_id='core',versions=['2'])],game_claims=[claim])
        r=report([item('a.package', A),item('b.package', B)],[row,release('core','2',[B])])
        mod=next(x for x in r['releases'] if x['mod_id']=='mod')
        self.assertEqual(mod['dependencies'][0]['status'],'SATISFIED')
        self.assertEqual(mod['game_claim'],'CATALOG_CLAIM_COMPATIBLE')
        r=report([item('a.package', A)],[row],build='1.121.343.1030')
        self.assertEqual(r['releases'][0]['game_claim'],'UNKNOWN')
        self.assertEqual(r['releases'][0]['dependencies'][0]['status'],'NOT_VERIFIED')
    def test_stale_claim(self):
        row=release('mod','1',[A],game_claims=[dict(build=CTX['build'],platform='windows',packs=[],status='compatible',**SOURCE)])
        r=report([item('a.package', A)],[row],as_of='2027-02-01')
        self.assertEqual(r['releases'][0]['game_claim'],'UNKNOWN')
    def test_ambiguous_latest_rejected(self):
        with self.assertRaises(ValueError):
            report([],[release('mod','1',[A],latest_observed=True),release('mod','2',[B],latest_observed=True)])
    def test_fingerprint_read_only_and_drift(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'Mods';root.mkdir();p=root/'a.package';p.write_bytes(b'abc')
            inv=dict(items=[dict(path=p.name,bytes=3,issues=[])])
            result=fingerprint_inventory(root,inv)
            self.assertEqual(result['items'][0]['sha256'],hashlib.sha256(b'abc').hexdigest())
            self.assertEqual(p.read_bytes(),b'abc')
            p.write_bytes(b'abcd')
            self.assertIsNone(fingerprint_inventory(root,inv)['items'][0]['sha256'])
    def test_contradictory_claims_remain_unknown(self):
        claim=dict(build=CTX['build'],platform='windows',packs=[],status='compatible',**SOURCE)
        row=release('mod','1',[A],game_claims=[claim,dict(claim,status='incompatible')])
        self.assertEqual(report([item('a.package', A)],[row])['releases'][0]['game_claim'],'UNKNOWN')
    def test_observation_diff(self):
        catalog=[release('mod','1',[A]),release('mod','2',[B])]
        a=report([item('a.package', A)],catalog)
        b=report([item('b.package', B)],catalog)
        self.assertEqual(compare_reports(a,b),[dict(mod_id='mod',previously_identified='1',currently_identified='2')])
    def test_exact_pair_and_configuration_claims(self):
        members=[dict(mod_id='betterinstincts',version='1',sha256=[A]),dict(mod_id='other',version='2',sha256=[B])]
        claim=dict(members=members,scope='pair',build=CTX['build'],platform='windows',packs=[],status='incompatible',**SOURCE)
        catalog=dict(schema=SCHEMA,releases=[release('betterinstincts','1',[A]),release('other','2',[B])],coexistence_claims=[claim,dict(claim,scope='configuration',status='compatible')])
        inv=dict(items=[item('a.package', A),item('b.package', B)])
        r=assess(inv,catalog,**CTX)
        self.assertEqual(r['pair_assessments'][0]['status'],'CATALOG_CLAIM_INCOMPATIBLE')
        self.assertEqual(r['configuration_claim'],'CATALOG_CLAIM_COMPATIBLE')
        self.assertEqual(r['coexistence'],'REVIEW_REQUIRED')
        self.assertFalse(r['gameplay_certified'])
        r=assess(dict(items=inv['items']+[item('unknown.package',C)]),catalog,**CTX)
        self.assertEqual(r['configuration_claim'],'UNKNOWN')
        self.assertEqual(r['pair_assessments'][0]['status'],'CATALOG_CLAIM_INCOMPATIBLE')
        r=assess(inv,catalog,**(CTX | dict(packs=['EP01'])))
        self.assertEqual(r['configuration_claim'],'UNKNOWN')
        self.assertEqual(r['pair_assessments'][0]['status'],'UNKNOWN')
    def test_combination_hash_mismatch_rejected(self):
        claim=dict(members=[dict(mod_id='betterinstincts',version='1',sha256=[C]),dict(mod_id='other',version='2',sha256=[B])],scope='pair',build=CTX['build'],platform='windows',packs=[],status='compatible',**SOURCE)
        with self.assertRaises(ValueError):
            assess(dict(items=[]),dict(schema=SCHEMA,releases=[release('betterinstincts','1',[A]),release('other','2',[B])],coexistence_claims=[claim]),**CTX)
    def test_path_escape_rejected(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'Mods';root.mkdir()
            with self.assertRaises(ValueError):
                fingerprint_inventory(root,dict(items=[dict(path='../saves/a.package',bytes=3)]))

if __name__=='__main__': unittest.main()
