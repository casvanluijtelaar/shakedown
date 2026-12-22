// @check US-112 MAN-02 a second hand over to p1 right after the first, with one thing to look for
// @tags US-112 acceptance
// @setups ded

["place p1", {
    ["p1", AGLToASL [170, 170, 0], 0] call skd_fnc_place;
}] call skd_fnc_step;

["p1", [
    "The second hand over: you stand in the open with no crate near you."
]] call skd_fnc_handOver;
