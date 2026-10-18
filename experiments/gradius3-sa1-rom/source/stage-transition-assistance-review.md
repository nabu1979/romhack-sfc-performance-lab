# Boss traversal assistance and validation scope

The dedicated assisted-traversal frontend sets only the little-endian word at D4/D5 to0001 during active gameplay (main4/substate6). The original ROM instruction sequence at00:D808 is LDA DP$D4; BNE D819 (RTL). With D4 nonzero, the routine skips writing player death state2 to$0212. This is player death inhibition, not a modified boss, artificial boss defeat, or stage-clear injection.

The assisted frontend leaves boss HP, CE, and stage fields untouched; ordinary firing produces the observed initialized boss HP16, successive unit decrements through1, and death-object type3/HP0. Raw boss HP32768 before initialization is not counted as a hit sequence. The separate CE-forcing diagnostic frontend is excluded from this verification.

The fix2 baseline defeats the boss under this same assistance, advances the stage field, then stops after four advancing stage2 updates. Its active world timer stays unchanged for258 observed frames. Thus assistance does not mask the reported transition freeze in the control build. The candidate must show the corresponding boss sequence and at least600 advancing stage2 updates, with successful runtime guards; a stage-field flip alone does not pass.

The complete candidate4 chain will be hash-checked from cold boot through its own saved states. Earlier segments use fast guarded observation, which has no effective-address audit coverage; boss and stage2 continuation segments use full auditing. This is bounded emulator evidence, not whole-game, unassisted-playthrough, or hardware certification.
