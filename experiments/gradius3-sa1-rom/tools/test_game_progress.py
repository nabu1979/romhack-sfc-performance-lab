import unittest
from check_game_progress import check

class GameProgressTests(unittest.TestCase):
    def rows(self,n,advance=True,busy=False,pause=False):
        return [dict(frame=str(i),state='2',main_substate='1',substate='6',pause=str(int(pause)),busy=str(int(busy)),completed=str(i if advance else 5),world_timer=str(i if advance else 10),framebuffer_hash=str(i if advance else 44),audio_samples=str(i*1600),cpu_pc=str(0x3318),sa1_pc=str(0x22031b)) for i in range(n)]
    def test_audio_only_freeze_rejected(self):
        r=check(self.rows(300,False,True));self.assertEqual(len(r['stalls']),1);self.assertTrue(r['stalls'][0]['audio_advancing'])
    def test_healthy_long_play(self):self.assertFalse(check(self.rows(3000))['stalls'])
    def test_pause_is_allowed(self):self.assertFalse(check(self.rows(600,False,False,True))['stalls'])
    def test_short_slowdown_is_allowed(self):self.assertFalse(check(self.rows(60,False,True))['stalls'])
    def test_busy_stall_with_changing_picture_rejected(self):
        rows=self.rows(300,False,True)
        for i,x in enumerate(rows):x['framebuffer_hash']=str(i)
        self.assertTrue(check(rows)['stalls'])

    def test_lifecycle_busy_stall_rejected(self):
        rows=self.rows(300,False,True)
        for x in rows:x.update(main_substate='4',substate='12')
        self.assertTrue(check(rows)['stalls'])
    def test_idle_title_without_busy_is_allowed(self):
        rows=self.rows(300,False,False)
        for x in rows:x.update(main_substate='4',substate='12')
        self.assertFalse(check(rows)['stalls'])

    def test_uninitialized_boot_mailbox_is_not_busy(self):
        rows=self.rows(300,False,False)
        for x in rows:x.update(state='255',main_substate='255',busy='255')
        self.assertFalse(check(rows)['stalls'])

    def test_completed_updates_with_stuck_world_rejected(self):
        rows=self.rows(300)
        for x in rows:x['world_timer']='17'
        self.assertTrue(check(rows)['stalls'])
    def test_world_timer_wrap_allowed(self):
        rows=self.rows(300)
        for i,x in enumerate(rows):x['world_timer']=str((65500+i)&65535)
        self.assertFalse(check(rows)['stalls'])
