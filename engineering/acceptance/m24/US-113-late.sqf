// @check US-113 MAN-03 MCH-01 the late p3 joins
// @tags US-113 acceptance
// @setups ded
// @timeout 200

["p3"] call skd_fnc_join;

["p3 is in the session", {
    [[] call skd_fnc_machines, "==", ["server", "p1", "p2", "p3"], "skd_fnc_machines after the join"] call skd_fnc_expect;
}] call skd_fnc_step;
