// @check US-113 MAN-03 MCH-01 p2 and then p1 leave and join again, and the late p3 joins
// @tags US-113 acceptance
// @setups ded
// @timeout 400

["p2"] call skd_fnc_leave;
["p2"] call skd_fnc_join;
["p1"] call skd_fnc_leave;
["p1"] call skd_fnc_join;
["p3"] call skd_fnc_join;

["every client is in the session", {
    [[] call skd_fnc_machines, "==", ["server", "p1", "p2", "p3"], "skd_fnc_machines after the joins"] call skd_fnc_expect;
}] call skd_fnc_step;
