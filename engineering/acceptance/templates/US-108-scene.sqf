// @check US-108 parallel scene {N} of 8: a crate, ten boxes, a value the server sets 3 s later and a scheduled loop on p1
// @tags US-108 acceptance
// @setups sp
// @timeout 60

// A check of the kind the parallel run is for: it builds a scene, uses a behaviour of the fixture
// (fixture-mod.md: the crate and a replicated value set later), waits on its outcome and runs scheduled code.
private _at = ["p1", { getPosASL player }] call skd_fnc_on;
private _crate = ["skdfx_Crate", _at vectorAdd [3, 3, 0], 0] call skd_fnc_create;
for "_i" from 1 to 10 do {
    ["Land_WoodenBox_F", _at vectorAdd [-11 + 2 * _i, 10 + {N}, 0], 0] call skd_fnc_create;
};
["the crate is closed and carries its action", {
    ["p1", { !((objectFromNetId (_this select 0)) getVariable ["skdfx_open", false]) }, "==", true,
        "the crate is not open", 10, [netId (_this select 0)]] call skd_fnc_expectOn;
}, [_crate]] call skd_fnc_step;
// skdfx_flag survives the reset, so the value awaited is one of this execution.
private _token = floor (random 1000000);
["p1", { [_this select 0, 3] call skdfx_fnc_setFlagLater }, [_token]] call skd_fnc_on;
["wait for the value set 3 s later", {
    ["p1", { !isNil "skdfx_flag" && { skdfx_flag isEqualTo (_this select 0) } }, "the value reached p1", 30, [_this select 0]] call skd_fnc_waitUntil;
}, [_token]] call skd_fnc_step;
["a scheduled loop of 2 s of mission time ends", {
    ["p1", { m22_loop = false; [] spawn { private _s = 0; for "_i" from 1 to 40 do { _s = _s + _i; sleep 0.05 }; m22_loop = _s > 0 }; true }] call skd_fnc_on;
    ["p1", { !isNil "m22_loop" && { m22_loop } }, "the loop ended", 30] call skd_fnc_waitUntil;
}] call skd_fnc_step;
