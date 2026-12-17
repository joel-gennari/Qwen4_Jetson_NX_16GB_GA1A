"""Supply two additional reviewed examples without disclosing the final checks."""
from dataclasses import dataclass

from quality.ista110.repairs import Repair
from quality.ista113.probes import caller_probes
from quality.ista114.repairs import CASES as ORIGINAL, PROBES as EXAMPLES


@dataclass(frozen=True)
class WithEvidence(Repair):
    @property
    def prompt(self):
        extra = []
        for args, expected in caller_probes(self, EXAMPLES):
            call = ', '.join(map(repr, args))
            extra.append(f'Checked example: run({call}) == {expected!r}')
        return super().prompt.replace('Return only one Python', '\n'.join(extra) + '\nReturn only one Python')


CASES = [WithEvidence(**vars(c)) for c in ORIGINAL]

# A separate screen for comparing both banks after the old probes become visible.
PROBES = {
    'slot_ids': [([[[1, 6, 2], [1, 2, 7], [3, 6, 1], [4, 7, 2]], 2], [0, 1, 0, 0]),
                 ([[[4, 5, 6], [4, 7, 1], [5, 5, 1], [6, 9, 8]], 1], [0, -1, 0, 0])],
    'edit_log': [([list('abc<<>')], ['ab', 1]), ([list('z<k>>')], ['k', 0])],
    'choose_jobs': [([[[5, 7, 2], [0, 1, -3], [1, 3, 1], [3, 5, 2]]], [0, 2, 3]),
                    ([[[2, 5, 3], [0, 2, 2], [0, 4, 5], [1, 6, 5]]], [2])],
    'rewrite': [([list('bababbab')], 'bb'), ([list('zabbbaab')], 'zabx')],
    'standings': [([[[5, 8], [2, 8], [7, 7]], 1], [[1, 2], [1, 5]]),
                  ([[[6, 3], [5, 2], [8, 3], [7, -5]], 3], [[1, 6], [1, 8], [3, 5]])],
    'rain_units': [([[0, 1, 2, 6]], 0), ([[6, 2, 2, 1, 4]], 7)],
}
