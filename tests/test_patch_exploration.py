import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
import os, pathlib, unittest, json
from patch_exploration import patch_bank, hash_name, iter_leaves, params, object_kind, SOURCE_START
BANK=pathlib.Path(os.environ['ELDEN_RING_LOCAL_BANK']) if os.environ.get('ELDEN_RING_LOCAL_BANK') else None
MASTER=1001573296
FIGHT=hash_name('FieldBattle')
NORMAL=hash_name('FieldNormal')
def objects(bank):
    return {x['id']['Hash']: x for x in bank['sections'][1]['body']['HIRC']['objects'] if 'Hash' in x['id']}
def resolve(tree, keys):
    n=tree
    for key in keys:
        n=next((x for x in n['children'] if x['key']==key),next((x for x in n['children'] if x['key']==0),None))
        if n is None:
            return None
    return n['node_id']
@unittest.skipUnless(BANK is not None and BANK.is_file(), "ELDEN_RING_LOCAL_BANK not available; local bank integration tests omitted")
class TestExploration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=json.loads(BANK.read_text(encoding='utf-8'))
        cls.media=[{'id':f'fixture-{i}', 'wem':f'fixture-{i}.wem', 'wem_bytes':100+i,'sample_rate':48000,'sample_count':(180+i)*48000,'wem_sha256':f'{i:064x}','channels':2} for i in range(20)]
        cls.after,cls.report=patch_bank(cls.before,cls.media)
        cls.old=objects(cls.before);cls.new=objects(cls.after)
    def test_master_nonexploration_and_silence_routes_are_unchanged(self):
        before=dict((p,n['node_id'])for p,n in iter_leaves(self.old[MASTER]['body']['MusicSwitchContainer']['tree']))
        after=dict((p,n['node_id'])for p,n in iter_leaves(self.new[MASTER]['body']['MusicSwitchContainer']['tree']))
        selected={tuple(x['path']) for x in self.report['routes']}
        self.assertEqual(before.keys(),after.keys())
        self.assertGreaterEqual(len(selected),20)
        for p,n in before.items():
            if p not in selected: self.assertEqual(n,after[p])
            else:
                self.assertEqual((0,0,0), (p[0],p[1],p[3]))
                self.assertNotEqual(n,after[p]);self.assertNotEqual(n,0)
        self.assertIn((0,0,hash_name('Bgm_000_Green'),0,0,0,0),selected)
        self.assertIn((0,0,hash_name('Bgm_020_Mountain'),0,hash_name('DayTime'),0,0),selected)
        self.assertNotIn((0,0,hash_name('Bgm_052_Hill'),0,0,hash_name('A'),0),selected)
        self.assertNotIn((0,0,hash_name('Bgm_210_CenterFortress'),0,0,hash_name('B'),0),selected)
    def test_exploration_and_combat_switch_resolution(self):
        for g in self.report['gates']:
            a=self.new[g['gate']]['body']['MusicSwitchContainer']
            self.assertEqual(a['arguments'],[{'group_id':hash_name('FieldBattleState')}])
            for k in (0,NORMAL):
                self.assertEqual(resolve(a['tree'],[k]),g['playlist'])
            self.assertEqual(resolve(a['tree'],[FIGHT]),g['combat_clone'])
            self.assertNotEqual(g['combat_clone'],g['playlist'])
            self.assertEqual(self.old[g['original']]['body'].keys(),self.new[g['combat_clone']]['body'].keys())
    def test_playlists_rotate_and_each_source_matches_manifest(self):
        ids={x['id']:x for x in self.report['media']}
        self.assertEqual(len(ids),20)
        for gate in self.report['gates']:
            a=self.new[gate['playlist']]['body']['MusicRandomSequenceContainer']
            p=a['playlist_items']
            self.assertEqual((p[0]['loop_base'],p[0]['ers_type'],p[0]['child_count']),(0,0,20))
            self.assertEqual(len(p),21)
            self.assertTrue(all(x['loop_base']==1 for x in p[1:]))
            actual=[]
            for x in p[1:]:
                seg=self.new[x['segment_id']]['body']['MusicSegment']
                t=seg['music_node_params']['children']['items'][0]
                track=self.new[t]['body']['MusicTrack']
                actual.append(track['playlist'][0]['source_id'])
                self.assertAlmostEqual(seg['duration'],track['playlist'][0]['source_duration'])
                self.assertEqual(seg['markers'][0]['position'],0)
                self.assertEqual(seg['markers'][-1]['position'],seg['duration'])
                self.assertEqual(track['sources'][0]['media_information']['source_id'],actual[-1])
            self.assertEqual(set(actual),{x['source_id']for x in ids.values()})
    def test_existing_objects_unchanged_except_master_and_new_children_precede_parents(self):
        for k,x in self.old.items():
            if k!=MASTER: self.assertEqual(x,self.new[k])
        ordered=[x['id'].get('Hash') for x in self.after['sections'][1]['body']['HIRC']['objects']]
        pos={x:i for i,x in enumerate(ordered)}
        self.assertEqual(len([x for x in ordered if x is not None]),len(set(x for x in ordered if x is not None)))
        for k,x in self.new.items():
            if k in self.old: continue
            kind,a=next(iter(x['body'].items()))
            m=a.get('music_node_params',a.get('music_trans_node_params',{}).get('music_node_params',a))
            parent=m['node_base_params']['direct_parent_id']
            self.assertLess(pos[k],pos[parent])
            if 'children'in m:
                for c in m['children']['items']:self.assertLess(pos[c],pos[k])
    def test_native_combat_subtrees_retain_source_and_segment_metadata(self):
        for gate in self.report['gates']:
            mapping=gate['combat_nodes']
            for old,new in mapping.items():
                old_kind,a=object_kind(self.old[old]);new_kind,b=object_kind(self.new[new]);self.assertEqual(old_kind,new_kind)
                if old_kind=='MusicTrack':
                    self.assertEqual(a['sources'],b['sources'])
                    self.assertEqual(a['playlist'],b['playlist'])
                elif old_kind=='MusicSegment':
                    self.assertEqual(a['duration'],b['duration'])
                    self.assertEqual(a['markers'],b['markers'])
                if 'children'in params(a):
                    self.assertEqual([mapping[x]for x in params(a)['children']['items']],params(b)['children']['items'])
    def test_master_transition_membership_and_immediate_exploration_transitions(self):
        before=self.old[MASTER]['body']['MusicSwitchContainer']['music_trans_node_params']['transition_rules']
        after=self.new[MASTER]['body']['MusicSwitchContainer']['music_trans_node_params']['transition_rules']
        self.assertEqual(len(after),len(before)+2)
        for a,b in zip(before,after):
            for key in ('source_ids','destination_ids'):
                self.assertEqual(a[key],b[key][:len(a[key])])
            for key in ('source_transition_rule','destination_transition_rule','transition_object'):
                self.assertEqual(a[key],b[key])
        for rule in after[-2:]:self.assertEqual(rule['source_transition_rule']['sync_type'],'Immediate')
    def test_reserved_archive_source_collision_fails(self):
        with self.assertRaisesRegex(ValueError,'collision'):patch_bank(self.before,self.media,{SOURCE_START+1})
    def test_duplicates_and_invalid_manifest_fail_closed(self):
        with self.assertRaises(ValueError):patch_bank(self.before,[self.media[0],self.media[0]])
        with self.assertRaises(ValueError):patch_bank(self.before,[{**self.media[0],'sample_count':0},self.media[1]])
if __name__=='__main__':unittest.main()
