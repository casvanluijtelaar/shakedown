// @check US-108 a check of the dedicated setup, for the refusal of --parallel there
// @tags US-108 acceptance
// @setups ded

["one is one", {
    [1, "==", 1, "one"] call skd_fnc_expect;
}] call skd_fnc_step;
