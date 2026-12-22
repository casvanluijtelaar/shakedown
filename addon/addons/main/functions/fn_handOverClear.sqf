/*
    Removes the list of a hand over (MAN-01) from this machine's screen in both its forms, with the
    key that hides it (MAN-02), if it shows one.
*/
{
    ctrlDelete (uiNamespace getVariable [_x, controlNull]);
    uiNamespace setVariable [_x, controlNull];
} forEach ["skd_handOver", "skd_handOverLine"];
(uiNamespace getVariable ["skd_handOverKeys", [displayNull, -1, -1]]) params ["_display", "_down", "_up"];
if (!isNull _display) then {
    _display displayRemoveEventHandler ["KeyDown", _down];
    _display displayRemoveEventHandler ["KeyUp", _up];
};
uiNamespace setVariable ["skd_handOverKeys", nil];
uiNamespace setVariable ["skd_handOverHeld", false];
