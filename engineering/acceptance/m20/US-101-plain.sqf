// @check US-101 CFG-03 a check in a setup that loads no mod
// @tags US-101 acceptance

["p1 has a player", {
    ["p1", { !isNull player }, "==", true, "p1 has a player"] call skd_fnc_expectOn;
}] call skd_fnc_step;
