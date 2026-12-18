// @check US-108 p1 opens the fixture crate through its action, with a scene and scheduled code
// @tags US-108 parallel
// @setups sp-cba

// The scene SPK-26 measured with: ten vehicles and twenty ammo boxes, and a quad bike dropped
// from 60 m, whose fall runs on the game's physics.
private _scene = ["build the scene", {
    private _made = [];
    for "_i" from 0 to 19 do { _made pushBack (["Box_NATO_Ammo_F", AGLToASL [100 + 3 * _i, 110, 0], 0] call skd_fnc_create) };
    for "_i" from 0 to 9 do { _made pushBack (["B_Quadbike_01_F", AGLToASL [100 + 6 * _i, 120, 0], 0] call skd_fnc_create) };
    _made
}] call skd_fnc_step;
[count _scene, "==", 30, "the scene has thirty objects"] call skd_fnc_expect;
["drop a quad bike from 60 m", {
    private _bike = ["B_Quadbike_01_F", AGLToASL [160, 160, 60], 0] call skd_fnc_create;
    private _t = diag_tickTime;
    ["p1", { ((getPosATL (_this select 0)) select 2) < 1 }, "the quad bike lands", 15, [_bike]] call skd_fnc_waitUntil;
    ["fall (s)", diag_tickTime - _t] call skd_fnc_evidence;
}] call skd_fnc_step;

// The fixture crate opened through its scroll-menu action; the server counts it.
private _crate = ["skdfx_Crate", AGLToASL [130, 132, 0], 180] call skd_fnc_create;
["p1", AGLToASL [130, 130, 0], 0] call skd_fnc_place;
["p1", _crate, "Open crate"] call skd_fnc_useAction;
["p1", { (_this select 0) getVariable ["skdfx_open", false] }, "the crate is open", 10, [_crate]] call skd_fnc_waitUntil;
["p1", { missionNamespace getVariable ["skdfx_openCount", 0] }, ">=", 1, "the crate is counted opened"] call skd_fnc_expectOn;

// Scheduled code, which a game shares with its frames: a loop timed on the wall clock.
["scheduled code", {
    private _t = diag_tickTime;
    private _n = 0;
    for "_i" from 1 to 1000000 do { _n = _n + 1 };
    ["scheduled loop (s)", diag_tickTime - _t] call skd_fnc_evidence;
    [_n, "==", 1000000, "the scheduled loop ran to its end"] call skd_fnc_expect;
}] call skd_fnc_step;
["frame rate", diag_fps] call skd_fnc_evidence;
