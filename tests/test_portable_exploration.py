import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
"""Portable tests using entirely synthetic bank metadata; no game data."""
import copy
import unittest
from patch_exploration import (
    MASTER,GATE_TEMPLATE,PLAYLIST_TEMPLATE,SEGMENT_TEMPLATE,TRACK_TEMPLATE,SOURCE_START,
    hash_name,iter_leaves,patch_bank,tree_node,update_tree,verify_readback,
)

def node_base(parent,volume=0):
    return {'direct_parent_id':parent,'override_bus_id':0,
            'node_initial_params':{'prop_initial_values':[{'Volume':volume}]}}
def music_params(parent,children,volume=0):
    return {'node_base_params':node_base(parent,volume),
            'children':{'count':len(children),'items':children},'stingers':[]}
def transitions(parent,children,volume=0):
    rule={'source_ids':[-1],'destination_ids':[-1],
          'source_transition_rule_count':1,'destination_transition_rule_count':1,
          'source_transition_rule':{'sync_type':'Immediate','transition_time':500},
          'destination_transition_rule':{'jump_to_id':0,'transition_time':500},
          'transition_object':{'segment_id':0},'alloc_trans_object_flag':0}
    return {'music_node_params':music_params(parent,children,volume),
            'transition_rule_count':1,'transition_rules':[rule]}
def obj(n,kind,body):
    return {'id':{'Hash':n},'size':1,'body':{kind:body}}
def branch(place,target):
    leaf=tree_node(0,target)
    for _ in range(3):leaf=tree_node(children=[leaf])
    return tree_node(place,children=[leaf])
def fixture():
    root=tree_node(children=[tree_node(children=[tree_node(children=[
        branch(hash_name('Bgm_000_Green'),GATE_TEMPLATE),
        branch(hash_name('Bgm_111_Hub'),GATE_TEMPLATE),
    ])])])
    master={'music_trans_node_params':transitions(0,[GATE_TEMPLATE],5),
            'tree':root,'arguments':[{'group_id':hash_name(x)}for x in [
                'LoopCheck','BgmEnemyType','BgmPlaceType','BossBattleState','TimeZone','Unknown','CommonPlaceType']],
            'tree_size':0,'continue_playback':1}
    update_tree(master)
    gate={'music_trans_node_params':transitions(MASTER,[PLAYLIST_TEMPLATE]),
          'tree':tree_node(children=[tree_node(0,PLAYLIST_TEMPLATE)]),
          'arguments':[{'group_id':hash_name('FieldBattleState')}],
          'tree_depth':1,'group_types':['State'],'continue_playback':1}
    update_tree(gate)
    playlist={'music_trans_node_params':transitions(GATE_TEMPLATE,[SEGMENT_TEMPLATE]),
              'playlist_item_count':2,'playlist_items':[
                  {'segment_id':0,'playlist_item_id':50,'child_count':1,'ers_type':0,'loop_base':0},
                  {'segment_id':SEGMENT_TEMPLATE,'playlist_item_id':51,'child_count':0,'ers_type':4294967295,'loop_base':0},
              ]}
    segment={'music_node_params':music_params(PLAYLIST_TEMPLATE,[TRACK_TEMPLATE]),
             'duration':13000.,'markers':[{'id':1,'position':0},{'id':2,'position':13000.}]}
    track={'node_base_params':node_base(SEGMENT_TEMPLATE),'sources':[
        {'media_information':{'source_id':1234,'in_memory_media_size':100}}],
        'playlist':[{'source_id':1234,'source_duration':13000.}],'clip_items':[]}
    nodes=[obj(TRACK_TEMPLATE,'MusicTrack',track),obj(SEGMENT_TEMPLATE,'MusicSegment',segment),
           obj(PLAYLIST_TEMPLATE,'MusicRandomSequenceContainer',playlist),
           obj(GATE_TEMPLATE,'MusicSwitchContainer',gate),obj(MASTER,'MusicSwitchContainer',master)]
    return {'sections':[{}, {'body':{'HIRC':{'object_count':len(nodes),'objects':nodes}}}]}
def media():
    return [{'id':'one','wem':'one.wem','wem_bytes':123,'wem_sha256':'1'*64,'sample_count':48000*3,'sample_rate':48000,'channels':2},
            {'id':'two','wem':'two.wem','wem_bytes':321,'wem_sha256':'2'*64,'sample_count':48000*4,'sample_rate':48000,'channels':2}]
def index(bank):
    return {x['id']['Hash']:x['body'] for x in bank['sections'][1]['body']['HIRC']['objects']}

class TestPortable(unittest.TestCase):
    def test_shared_native_route_stays_untouched_and_new_rotation_is_distinct(self):
        original=fixture();before=copy.deepcopy(original);after,report=patch_bank(original,media())
        self.assertEqual(before,original)
        self.assertEqual(len(report['gates']),1)
        r=report['gates'][0];i=index(after)
        paths=dict((p,n['node_id'])for p,n in iter_leaves(i[MASTER]['MusicSwitchContainer']['tree']))
        self.assertEqual(paths[(0,0,hash_name('Bgm_111_Hub'),0,0,0,0)],GATE_TEMPLATE)
        self.assertEqual(paths[(0,0,hash_name('Bgm_000_Green'),0,0,0,0)],r['gate'])
        gate=i[r['gate']]['MusicSwitchContainer']
        self.assertEqual({p[0]:n['node_id']for p,n in iter_leaves(gate['tree'])},
                         {0:r['playlist'],hash_name('FieldNormal'):r['playlist'],hash_name('FieldBattle'):r['combat_clone']})
        playlist=i[r['playlist']]['MusicRandomSequenceContainer']['playlist_items']
        self.assertEqual([x['loop_base']for x in playlist],[0,1,1])
        self.assertEqual(set(r['ordered_sources']),{SOURCE_START,SOURCE_START+1})
        self.assertEqual(i[GATE_TEMPLATE],index(before)[GATE_TEMPLATE])
    def test_duplicate_and_reserved_sources_rejected(self):
        with self.assertRaises(ValueError):patch_bank(fixture(),[media()[0]]*2)
        with self.assertRaises(ValueError):patch_bank(fixture(),media(),{SOURCE_START})
    def test_readback_detects_wrong_source_duration(self):
        bank,report=patch_bank(fixture(),media());actual=copy.deepcopy(bank)
        verify_readback(bank,actual,report)
        i=index(actual);p=i[report['gates'][0]['playlist']]['MusicRandomSequenceContainer']
        s=i[p['playlist_items'][1]['segment_id']]['MusicSegment'];s['duration']+=100
        with self.assertRaisesRegex(ValueError,'readback mismatch'):verify_readback(bank,actual,report)
if __name__=='__main__':unittest.main()
