// @check US-109 p1 crashes in the fixture's extension while the check waits on it
// @tags US-109 acceptance
// @setups sp
// @timeout 60

// fixture-mod.md: a crash with no delay followed by a wait puts the lost machine first.
["p1", { [0] call skdfx_fnc_crash }] call skd_fnc_on;
["wait on p1 for a condition that never holds", {
    ["p1", { false }, "a condition that never holds", 50] call skd_fnc_waitUntil;
}] call skd_fnc_step;
