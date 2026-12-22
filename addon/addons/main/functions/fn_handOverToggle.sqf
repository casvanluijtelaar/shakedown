/*
    skd_fnc_handOverToggle [] - changes the form of the hand over's list on this machine's screen
    (MAN-02; check API, "Handing over to a manual tester"), as Ctrl+Shift+H does: from the whole
    list to one line that names how to show it, and back. Run through exec on a game client.

    Returns: the list's new form, "open" or "hidden", or "none" when this machine shows no list.
*/
private _list = uiNamespace getVariable ["skd_handOver", controlNull];
private _line = uiNamespace getVariable ["skd_handOverLine", controlNull];
if (isNull _list) exitWith { "none" };
private _open = !ctrlShown _list;
_list ctrlShow _open;
_line ctrlShow !_open;
["hidden", "open"] select _open
