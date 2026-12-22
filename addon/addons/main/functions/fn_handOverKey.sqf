/*
    The key of a hand over's list (MAN-02): the KeyDown and KeyUp handlers that
    skd_fnc_handOverShow adds to display 46 call it.

    A held key repeats its KeyDown until one KeyUp (SPK-27), so a press toggles the list at its
    first KeyDown and is the list's until H's KeyUp. The person may let go of Ctrl or Shift before
    H, and H's last repeats must not reach the game or a mod as another key.

    Arguments: [down, key, shift, ctrl, alt] - down Boolean, key the DIK code.
    Returns: true when the key is the list's and goes no further, false for every other key.
*/
params ["_down", "_key", "_shift", "_ctrl", "_alt"];
// 35 is DIK_H.
if (_key != 35) exitWith { false };
if (!_down) exitWith {
    uiNamespace setVariable ["skd_handOverHeld", false];
    false
};
if (uiNamespace getVariable ["skd_handOverHeld", false]) exitWith { true };
if (!_shift || !_ctrl || _alt) exitWith { false };
uiNamespace setVariable ["skd_handOverHeld", true];
call skd_fnc_handOverToggle;
true
