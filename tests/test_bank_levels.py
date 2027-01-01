import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src/python"))
import unittest
from bank_levels import compensate_track_volumes


def node(kind, id_, parent, volume, sources=()):
    p = {'direct_parent_id':parent, 'override_bus_id':0, 'node_initial_params':{
          'prop_initial_values':[{'Priority':80}, {'Volume':volume}], 'prop_ranged_modifiers':{'entries':[]}},
          'state_chunk':{'state_group_chunks':[]},'initial_rtpc':{'rtpcs':[]}}
    b={'node_base_params':p}
    if kind == 'MusicTrack':
        b['sources']=[{'media_information':{'source_id':i}} for i in sources]
    elif kind == 'MusicSegment':b={'music_node_params':b}
    else:b={'music_trans_node_params':{'music_node_params':b}}
    return {'id':{'Hash':id_},'body':{kind:b}}


def bank(*objects):return {'sections':[{'body':{'HIRC':{'objects':list(objects)}}}]}


class BankLevelTests(unittest.TestCase):
    def test_compensation_is_at_track_only(self):
        parent=node('MusicSwitchContainer',1,0,5)
        seg=node('MusicSegment',2,1,-8)
        track=node('MusicTrack',3,2,1,[99])
        unrelated=node('MusicTrack',4,2,1,[100])
        report=compensate_track_volumes(bank(parent,seg,track,unrelated),{99:-2.5})
        values=track['body']['MusicTrack']['node_base_params']['node_initial_params']['prop_initial_values']
        self.assertEqual(values,[{'Priority':80},{'Volume':.5}])
        self.assertEqual(report['references'][0]['effective_after_db'],-2.5)
        self.assertEqual(report['references'][0]['effective_before_db'],-2)
        self.assertEqual(unrelated['body']['MusicTrack']['node_base_params']['node_initial_params']['prop_initial_values'][1],{'Volume':1})

    def test_mixed_sources_rejected(self):
        with self.assertRaises(ValueError):
            compensate_track_volumes(bank(node('MusicTrack',3,0,0,[99,100])),{99:-2.5})

if __name__ == '__main__':unittest.main()
