# ChessPieceSync: Fusion add-in that keeps the Fusion project "Chess Board" a mirror of
# the local folder Chess Board/CAD/ (folders, new versions of changed parts, uploads,
# appearances, and the referenced assembly "Pieces > Chess Set").
#
# This file is only the loader: the button, the request-file watcher and the event that
# runs a sync on Fusion's main thread. The sync itself is in sync_core.py, which is
# RELOADED BEFORE EVERY SYNC, so changes to it need no Stop/Run of the add-in (only a
# reinstall with tools/install_fusion_sync.ps1). Changes to this file do need Stop/Run.
#
# Triggers: the build scripts write CAD/_sync/fusion-sync-request.txt
# (run_make_piece_bodies.ps1, run_make_base.ps1); or by hand: Utilities > Add-Ins
# panel > "Sync chess pieces".
# Source of truth: Chess Board/tools/fusion/ChessPieceSync/ (copied into Fusion's AddIns
# folder by tools/install_fusion_sync.ps1).

import adsk.core, traceback, threading, os, sys, importlib

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

REQUEST = os.path.join(r"C:\Users\15129\Desktop\Projects\Chess\Chess Board", "CAD", "_sync",
                       "fusion-sync-request.txt")
EVENT_ID = "ChessPieceSync_request"
CMD_ID = "ChessPieceSync_cmd"

app = adsk.core.Application.get()
ui = app.userInterface
handlers = []
stop_flag = threading.Event()
busy = threading.Event()
fired = threading.Event()
custom_event = None


def do_sync(reason):
    if busy.is_set():
        return
    busy.set()
    try:
        import sync_core
        importlib.reload(sync_core)
        sync_core.run_sync(reason)
    except Exception:
        ui.messageBox(traceback.format_exc(), "Sync chess pieces")
    finally:
        busy.clear()


class RequestHandler(adsk.core.CustomEventHandler):
    def notify(self, args):
        try:
            fired.clear()
            if os.path.exists(REQUEST):
                try:
                    os.remove(REQUEST)
                except Exception:
                    pass
                do_sync("build finished")
        except Exception:
            ui.messageBox(traceback.format_exc(), "Sync chess pieces")


class CmdExecute(adsk.core.CommandEventHandler):
    def notify(self, args):
        do_sync("by hand")


class CmdCreated(adsk.core.CommandCreatedEventHandler):
    def notify(self, args):
        h = CmdExecute()
        args.command.execute.add(h)
        handlers.append(h)


class Watcher(threading.Thread):
    def run(self):
        while not stop_flag.wait(5):
            if os.path.exists(REQUEST) and not busy.is_set() and not fired.is_set():
                fired.set()
                app.fireCustomEvent(EVENT_ID, "")


def run(context):
    global custom_event
    try:
        custom_event = app.registerCustomEvent(EVENT_ID)
        h = RequestHandler()
        custom_event.add(h)
        handlers.append(h)
        cd = ui.commandDefinitions.itemById(CMD_ID)
        if cd:
            cd.deleteMe()
        cd = ui.commandDefinitions.addButtonDefinition(
            CMD_ID, "Sync chess pieces",
            "Make the Fusion project match the local CAD folder: new versions of changed designs, uploads of new ones, same folders, appearances, and the Chess Set assembly.")
        c = CmdCreated()
        cd.commandCreated.add(c)
        handlers.append(c)
        panel = ui.allToolbarPanels.itemById("SolidScriptsAddinsPanel")
        if panel and not panel.controls.itemById(CMD_ID):
            panel.controls.addCommand(cd)
        stop_flag.clear()
        Watcher(daemon=True).start()
        try:
            import time
            with open(os.path.join(os.path.dirname(REQUEST), "fusion-sync-log.txt"), "a",
                      encoding="utf-8") as f:
                f.write("%s  add-in loaded\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        except Exception:
            pass
    except Exception:
        ui.messageBox(traceback.format_exc(), "ChessPieceSync")


def stop(context):
    try:
        stop_flag.set()
        panel = ui.allToolbarPanels.itemById("SolidScriptsAddinsPanel")
        if panel and panel.controls.itemById(CMD_ID):
            panel.controls.itemById(CMD_ID).deleteMe()
        cd = ui.commandDefinitions.itemById(CMD_ID)
        if cd:
            cd.deleteMe()
        if custom_event:
            app.unregisterCustomEvent(EVENT_ID)
    except Exception:
        pass
