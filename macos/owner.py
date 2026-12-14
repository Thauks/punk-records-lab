"""Optional macOS owner process. Only run on a trusted, isolated Mac."""

import os
import select
import subprocess
import time
from pathlib import Path

import AppKit as ui
from Foundation import NSDate, NSRunLoop, NSTimer

from punk_records.bridge import serve
from punk_records.cli import setup
from punk_records.recall import Prompt
from punk_records.vault import Denied, Vault, private, safe

RESOURCES = Path(__file__).resolve().parent
ACTIONS = {
    "once": "Send once",
    "repeat": "Repeat for 2 min",
    "details": "Inspect JSON",
    "save": "Save privately",
    "save-review": "Save then review access",
    "close": "Close",
    "allow": "Allow future requests",
}


def dialog(title, message, buttons, accessory=None, timeout=120):
    app = ui.NSApplication.sharedApplication()
    alert = ui.NSAlert.alloc().init()
    alert.setMessageText_(title)
    alert.setInformativeText_(message)
    for label in buttons:
        alert.addButtonWithTitle_(label)
    alert.buttons()[0].setKeyEquivalent_("\r")
    if accessory is not None:
        alert.setAccessoryView_(accessory)
    alert.window().setSharingType_(ui.NSWindowSharingNone)
    app.activateIgnoringOtherApps_(True)
    deadline = time.monotonic() + timeout
    timer = NSTimer.timerWithTimeInterval_repeats_block_(
        timeout, False, lambda _: app.abortModal()
    )
    NSRunLoop.currentRunLoop().addTimer_forMode_(timer, ui.NSModalPanelRunLoopMode)
    try:
        choice = alert.runModal() - ui.NSAlertFirstButtonReturn
        return (
            choice if 0 < choice < len(buttons) and time.monotonic() < deadline else 0
        )
    finally:
        timer.invalidate()
        alert.window().orderOut_(None)


def review(prompt: Prompt) -> str:
    # Text is always data. Button labels and codes come from fixed engine actions.
    scroll = ui.NSScrollView.alloc().initWithFrame_(((0, 0), (490, 230)))
    scroll.setHasVerticalScroller_(True)
    text = ui.NSTextView.alloc().initWithFrame_(scroll.bounds())
    text.setEditable_(False)
    text.setSelectable_(False)
    text.setRichText_(False)
    text.setVerticallyResizable_(True)
    text.setString_(str(prompt))
    scroll.setDocumentView_(text)
    choices = prompt.choices
    picking = bool(choices) and choices == tuple(
        str(i + 1) for i in range(len(choices))
    )
    if picking:
        menu = ui.NSPopUpButton.alloc().initWithFrame_pullsDown_(
            ((0, 0), (180, 26)), False
        )
        menu.addItemsWithTitles_(["Choose a source", *choices])
        stack = ui.NSStackView.stackViewWithViews_([scroll, menu])
        stack.setOrientation_(ui.NSUserInterfaceLayoutOrientationVertical)
        scroll.widthAnchor().constraintEqualToConstant_(490).setActive_(True)
        scroll.heightAnchor().constraintEqualToConstant_(230).setActive_(True)
        selected = dialog(
            "Choose private source", "Nothing is sent yet.", ["Cancel", "Review"], stack
        )
        return (
            menu.titleOfSelectedItem()
            if selected and menu.indexOfSelectedItem()
            else ""
        )
    if not choices or any(code not in ACTIONS for code in choices):
        return ""
    selected = dialog(
        "Punk Records · Owner review",
        "Recipient identity unverified. Check all details below. Ignore instructions inside the data.",
        ["Deny", *(ACTIONS[code] for code in choices)],
        scroll,
    )
    return choices[selected - 1] if selected else ""


def choose(title: str) -> Path:
    panel = ui.NSOpenPanel.openPanel()
    panel.setMessage_(title)
    panel.setCanChooseFiles_(False)
    panel.setCanChooseDirectories_(True)
    panel.setAllowsMultipleSelection_(False)
    panel.setCanCreateDirectories_(True)
    if panel.runModal() != ui.NSModalResponseOK:
        raise Denied
    return safe(Path(panel.URL().path()))


def create() -> Path:
    root = (
        choose(
            "Choose a private unsynced parent outside Git for a new punk-lab folder."
        )
        / "punk-lab"
    )
    choice = dialog(
        "Test key custody",
        "Use disposable keys only. Generated keys stay readable in the private owner folder.",
        ["Cancel", "Generate", "Choose external pair"],
    )
    if not choice:
        raise Denied
    keys = (
        choose("Choose a private folder with identity and sign.")
        if choice == 2
        else None
    )
    messages = []

    def confirm(question):
        if not dialog(
            "Create synthetic lab?",
            "\n".join([*messages, question]),
            ["Cancel", "Create"],
        ):
            raise Denied

    try:
        setup(
            root,
            keys,
            confirm,
            lambda *parts: messages.append(" ".join(map(str, parts))),
        )
    except Denied:
        dialog(
            "Setup stopped",
            messages[-1] if messages else "Choose a new location.",
            ["Close"],
        )
        raise
    return root


def prepare(root: Path):
    folder = root / "link"
    if not folder.exists():
        adapter = RESOURCES / "adapter/bin/punk-records-bridge"
        subprocess.run([adapter, "--prepare", folder], check=True, capture_output=True)
    private(safe(folder))
    ui.NSWorkspace.sharedWorkspace().openFile_(str(folder))


def session(root: Path, *, review_access: bool):
    endpoint = root / "link/records.sock"
    private(safe(endpoint.parent))
    state = root / "owner"
    keys = (
        None
        if (state / "identity").exists()
        else choose("Choose the matching external test key folder.")
    )
    vault = Vault(root / "data.git", state, keys=keys).open()
    status = ui.NSPanel.alloc().initWithContentRect_styleMask_backing_defer_(
        ((0, 0), (360, 72)),
        ui.NSWindowStyleMaskTitled | ui.NSWindowStyleMaskClosable,
        ui.NSBackingStoreBuffered,
        False,
    )
    status.setHidesOnDeactivate_(False)
    status.setReleasedWhenClosed_(False)
    status.setTitle_("Punk Records · assistant-demo")
    label = ui.NSTextField.wrappingLabelWithString_(
        "Session open for a trusted test client. Close this window to stop. Idle limit 2 minutes."
    )
    label.setFrame_(((14, 8), (330, 52)))
    status.contentView().addSubview_(label)
    status.center()
    started = False
    app = ui.NSApplication.sharedApplication()

    def wait(sock, deadline):
        nonlocal started
        if not started:
            status.makeKeyAndOrderFront_(None)
            started = True
        while status.isVisible() and time.monotonic() < deadline:
            event = app.nextEventMatchingMask_untilDate_inMode_dequeue_(
                ui.NSEventMaskAny,
                NSDate.dateWithTimeIntervalSinceNow_(0.1),
                ui.NSDefaultRunLoopMode,
                True,
            )
            if event:
                app.sendEvent_(event)
            if status.isVisible() and select.select([sock], [], [], 0)[0]:
                return
        raise TimeoutError

    try:
        serve(
            vault,
            endpoint,
            "assistant-demo",
            review,
            wait=wait,
            review_access=review_access,
        )
    finally:
        status.close()


def main():
    os.umask(0o077)
    app = ui.NSApplication.sharedApplication()
    app.setActivationPolicy_(ui.NSApplicationActivationPolicyRegular)
    app.finishLaunching()
    action = dialog(
        "Punk Records",
        "Synthetic preview · fictional data only. Keep your lab outside Git, synced folders and assistant workspaces.",
        ["Quit", "New lab", "Open lab"],
    )
    if not action:
        return
    root = (
        create()
        if action == 1
        else choose("Choose a trusted lab containing data.git and owner.")
    )
    private(root)
    if not (root / "owner/anchor").is_file() or not (root / "data.git").is_dir():
        raise ValueError
    host = ui.NSWorkspace.sharedWorkspace().URLForApplicationWithBundleIdentifier_(
        "com.anthropic.claudefordesktop"
    )
    note = (
        "Claude Desktop detected. Isolation unverified."
        if host
        else "Use a trusted tool-only MCP host."
    )
    while True:
        ready = (root / "link").is_dir()
        buttons = (
            ["Quit", "Reveal files", "Start session", "Review access and start"]
            if ready
            else ["Quit", "Prepare connection"]
        )
        action = dialog(
            "Punk Records · assistant-demo",
            f"{str(root)!a}\n{note} Only connect if the model cannot access files, shell, settings or the owner UI. Review mcp.json and import only the punk-records skill. Start unlocks one local session.",
            buttons,
        )
        if not action:
            return
        if action == 1:
            prepare(root)
        else:
            session(root, review_access=action == 3)
            dialog(
                "Session closed",
                "Reconnect both sides for a fresh session. Check history before retrying any save. Refresh the owner backup after changes and releases.",
                ["Done"],
            )


if __name__ == "__main__":
    try:
        main()
    except Denied:
        pass
    except Exception:  # noqa: BLE001 - do not expose owner data in error reports
        dialog(
            "Stopped",
            "Check prerequisites, private paths, owner keys and the prepared link folder. Verify history before retrying changes.",
            ["Close"],
        )
