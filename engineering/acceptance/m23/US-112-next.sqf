// @check US-112 RST-01 MAN-02 the first check of the run after a hand over finds no line of the list on p1's screen
// @tags US-112 acceptance
// @setups ded sp

["no line of the list is on p1's screen", {
    ["p1", {
        private _n = 0;
        {
            { if ("Shakedown: look for" in ctrlText _x || { "Ctrl+Shift+" in ctrlText _x }) then { _n = _n + 1 } } forEach allControls _x;
        } forEach allDisplays;
        _n
    }, "==", 0, "controls of the hand over's list on p1's displays"] call skd_fnc_expectOn;
}] call skd_fnc_step;
