// @check US-113 MAN-03 p1 is alive in singleplayer
// @tags US-113 acceptance
// @setups sp

["p1 is alive", {
    ["p1", { alive player }, "==", true, "p1's player is alive"] call skd_fnc_expectOn;
}] call skd_fnc_step;
