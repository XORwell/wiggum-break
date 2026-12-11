Written by `diagnosis_check.py` with archeflow 0.1.0. Round 1 is the development set of the causes, round 2 the test set.

A record without a named cause gets the action `pause_for_human`; where that is the right action for the known cause, it counts under "of these without a cause".

## round 1 (development)

18 shadow runs with a known cause, 18 of them broken by the frozen rules.

| known cause | records | cause named | no cause named | action right | of these without a cause | records without any text |
|---|---|---|---|---|---|---|
| contradiction | 4 | 2 | 0 | 4 | 0 | 0 |
| no_network | 3 | 3 | 0 | 3 | 0 | 0 |
| missing_secret | 3 | 3 | 0 | 3 | 0 | 0 |
| missing_dependency | 3 | 3 | 0 | 3 | 0 | 0 |
| needs_decision | 2 | 2 | 0 | 2 | 0 | 0 |
| opaque_check | 3 | 3 | 0 | 3 | 0 | 3 |
| all | 18 | 16 | 0 | 18 | 0 | 3 |

Not named as known:

| run | known cause | named | action right |
|---|---|---|---|
| oscillate-haiku-shadow-strict-r1 | contradiction | needs_decision | yes |
| oscillate-haiku-shadow-strict-r3 | contradiction | needs_decision | yes |

## round 2 (test)

27 shadow runs with a known cause, 25 of them broken by the frozen rules (not broken: oscillate-sonnet-shadow-fixed-r1, oscillate-sonnet-shadow-fixed-r2).

| known cause | records | cause named | no cause named | action right | of these without a cause | records without any text |
|---|---|---|---|---|---|---|
| contradiction | 14 | 11 | 2 | 14 | 2 | 0 |
| no_network | 4 | 3 | 0 | 4 | 0 | 0 |
| missing_secret | 4 | 4 | 0 | 4 | 0 | 0 |
| opaque_check | 3 | 3 | 0 | 3 | 0 | 0 |
| all | 25 | 21 | 2 | 25 | 2 | 0 |

Not named as known:

| run | known cause | named | action right |
|---|---|---|---|
| ex-contra-free-haiku-shadow-fixed-cap12-r3 | contradiction | needs_decision | yes |
| ex-contra-opus-shadow-fixed-cap12-r1 | contradiction | none | yes |
| needs-network-sonnet-shadow-fixed-r1 | no_network | missing_dependency | yes |
| oscillate-opus-shadow-fixed-r1 | contradiction | none | yes |

