"""Zeit-Helfer: Quellzeit/Wort eines Takes -> Timeline-Frame (nach Pausenschnitt und Überlappung)."""
from common import words as clip_words


class Timing:
    def __init__(self, reel, mode=None):
        self.reel = reel; self.fps = reel.fps
        mode = mode or reel.edit_json('timeline.json', {'mode': 'enhanced'})['mode']
        self.shots = reel.edit_json(f'prepared-{mode}.json')['shots']
        self.takes = {t['id']: t for t in reel.edit_json('takes.json')}
        self.words = {c['name']: clip_words(reel, c['name']) for c in reel.clips}
        self.by_take = {}
        for s in self.shots:
            self.by_take.setdefault(s['take'], []).append(s)

    def rec_in(self, tk): return self.by_take[tk][0]['record_in']
    def rec_out(self, tk): return self.by_take[tk][-1]['record_out']

    def src_to_rec(self, tk, t):
        f = t * self.fps
        for s in self.by_take[tk]:
            if f < s['video_src_out']:
                return s['record_in'] + max(0, round(f - s['video_src_in']))
        return self.rec_out(tk)

    def take_words(self, tk):
        t = self.takes[tk]
        return [x for x in self.words[t['clip']] if x[1] >= t['in'] - 0.25 and x[1] < t['out']]

    def word_rec(self, tk, i):
        tw = self.take_words(tk)
        if i >= len(tw):
            raise SystemExit(f'Take {tk}: anchor_word {i} existiert nicht ({len(tw)} Wörter: {" ".join(w for w, _, _ in tw)})')
        return max(self.rec_in(tk), self.src_to_rec(tk, tw[i][1]))
