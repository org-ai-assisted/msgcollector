#!/usr/bin/python3 -Bsu

## Copyright (C) 2014 troubadour <trobador@riseup.net>
## Copyright (C) 2014 - 2025 ENCRYPTED SUPPORT LLC <adrelanos@whonix.org>

"""
This script creates a GUI message dialog using PyQt6. It allows the user to specify
the type of message, title, and content, as well as customize the icon and position of the dialog.

Usage:
printf '%s' "<msg>" | /usr/libexec/msgcollector/msgdispatcher_dispatch_x.py <message_type> <title> <position> [icon]

Note that the message body is read from stdin to circumvent argument length
limits.

Arguments:
1. message_type: 'info', 'warning', or 'error'
2. title: The window title
3. position: The position of the dialog (e.g., "1" for top-left corner)
4. icon (optional): Path to a custom icon (defaults to a specific icon if not provided)

Example:
printf '%s' "This is a warning message." | \
  /usr/libexec/msgcollector/msgdispatcher_dispatch_x.py warning "Warning Title" "1" "/path/to/custom/icon.svg"
"""

import os
import sys
import signal
import argparse
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6 import QtCore, QtGui, QtWidgets
from guimessages.check_display import exit_if_no_gui


class SafeTextBrowser(QtWidgets.QTextBrowser):
    """
    Defense-in-depth QTextBrowser that refuses to load ANY resource.

    Messages are rendered via setHtml() from caller-constructed HTML. Refusing
    every resource load guarantees a message can never trigger a network or
    filesystem fetch (e.g. '<img src="http://...">'), even if an unsanitized
    value reaches the widget. Legitimate messages contain only text and links,
    never embedded resources.
    """

    def loadResource(self, resource_type, url):
        return None


def signal_handler(sig, frame):
    sys.exit(128 + sig)


class Ui_Dialog(object):
    def setupUi(self, Dialog, args, message_str):
        self.Dialog = Dialog
        self.title = args.title
        self.msg = message_str
        self.icon = args.icon
        self.pos = args.position

        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Expanding)
        sizePolicy.setHeightForWidth(Dialog.sizePolicy().hasHeightForWidth())
        Dialog.setSizePolicy(sizePolicy)
        Dialog.setWindowIcon(QIcon(self.icon))
        if self.pos == "1":
            Dialog.move(0, 0)

        self.gridLayout = QtWidgets.QGridLayout(Dialog)

        self.Info_Icon = QtWidgets.QLabel(Dialog)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Policy.Fixed, QtWidgets.QSizePolicy.Policy.Preferred)
        sizePolicy.setHeightForWidth(self.Info_Icon.sizePolicy().hasHeightForWidth())
        self.Info_Icon.setSizePolicy(sizePolicy)

        image = QtGui.QImage(args.itype)
        self.Info_Icon.setPixmap(QPixmap.fromImage(image))
        self.Info_Icon.setAlignment(
            QtCore.Qt.AlignmentFlag.AlignLeading
            | QtCore.Qt.AlignmentFlag.AlignLeft
            | QtCore.Qt.AlignmentFlag.AlignTop
        )
        self.gridLayout.addWidget(self.Info_Icon, 0, 0, 1, 1)

        self.Message = SafeTextBrowser(Dialog)
        sizePolicy = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Policy.Expanding, QtWidgets.QSizePolicy.Policy.Expanding)
        sizePolicy.setHeightForWidth(self.Message.sizePolicy().hasHeightForWidth())
        self.Message.setSizePolicy(sizePolicy)
        self.Message.setMinimumSize(QtCore.QSize(715, 0))
        self.Message.setFrameShape(QtWidgets.QFrame.Shape.StyledPanel)
        palette = QtGui.QPalette()
        brush = QtGui.QBrush(QtGui.QColor(255, 255, 255, 0))
        brush.setStyle(QtCore.Qt.BrushStyle.SolidPattern)
        palette.setBrush(
            QtGui.QPalette.ColorGroup.Active,
            QtGui.QPalette.ColorRole.Base,
            brush,
        )
        brush = QtGui.QBrush(QtGui.QColor(255, 255, 255, 0))
        brush.setStyle(QtCore.Qt.BrushStyle.SolidPattern)
        palette.setBrush(
            QtGui.QPalette.ColorGroup.Inactive,
            QtGui.QPalette.ColorRole.Base,
            brush,
        )
        brush = QtGui.QBrush(QtGui.QColor(244, 244, 244))
        brush.setStyle(QtCore.Qt.BrushStyle.SolidPattern)
        palette.setBrush(
            QtGui.QPalette.ColorGroup.Disabled,
            QtGui.QPalette.ColorRole.Base,
            brush,
        )
        self.Message.setPalette(palette)
        self.Message.setTextInteractionFlags(
            QtCore.Qt.TextInteractionFlag.LinksAccessibleByMouse
            | QtCore.Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.Message.setOpenExternalLinks(True)
        self.Message.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        self.gridLayout.addWidget(self.Message, 0, 1, 1, 2)

        self.buttonBox = QtWidgets.QDialogButtonBox(Dialog)
        self.buttonBox.setOrientation(QtCore.Qt.Orientation.Horizontal)
        self.buttonBox.setStandardButtons(QtWidgets.QDialogButtonBox.StandardButton.Ok)
        self.gridLayout.addWidget(self.buttonBox, 1, 1, 1, 1)

        self.retranslateUi(Dialog)
        self.buttonBox.accepted.connect(Dialog.accept)
        self.buttonBox.rejected.connect(Dialog.reject)
        QtCore.QMetaObject.connectSlotsByName(Dialog)

    def retranslateUi(self, Dialog):
        Dialog.setWindowTitle(self.title)
        self.Message.setHtml(self.msg)
        QtCore.QTimer.singleShot(0, self.setSize)

    def _available_geometry(self):
        ## PyQt6 primaryScreen() is Optional[QScreen]: None when no output is
        ## active (Wayland hotplug, headless compositor, all RandR outputs off).
        ## Qt5's QDesktopWidget null-checked; mirror that with an empty QRect so
        ## sizing/centering never dereferences None.
        screen = QtWidgets.QApplication.primaryScreen()
        if screen is None:
            return QtCore.QRect()
        return screen.availableGeometry()

    def setSize(self):
        messageHeight = int(self.Message.document().size().height())
        maximumHeight = int(self._available_geometry().height() - 25)
        if messageHeight <= maximumHeight:
            self.Dialog.resize(830, messageHeight + 55)
            self.center()
        else:
            self.Dialog.resize(830, maximumHeight)
            self.center()

    def center(self):
        frameGm = self.Dialog.frameGeometry()
        centerPoint = self._available_geometry().center()
        frameGm.moveCenter(centerPoint)
        self.Dialog.move(frameGm.topLeft())


def main():
    parser = argparse.ArgumentParser(description="Create a GUI message dialog using PyQt6.")
    parser.add_argument('message_type', choices=['info', 'warning', 'error'], help="Type of the message ('info', 'warning', or 'error')")
    parser.add_argument('title', help="The window title")
    parser.add_argument('position', help="The position of the dialog (e.g., '1' for top-left corner)")
    parser.add_argument('icon', nargs='?', default="/usr/share/icons/gnome/24x24/status/info.png", help="Path to a custom icon (optional)")

    args = parser.parse_args()

    message_str = sys.stdin.buffer.read().decode(
        encoding='utf-8',
        errors='surrogateescape',
    )

    idir = "/usr/share/icons/gnome-colors-common/scalable/status/"
    if args.message_type == "info":
        args.itype = os.path.join(idir, "dialog-information.svg")
    elif args.message_type == "warning":
        args.itype = os.path.join(idir, "dialog-warning.svg")
    elif args.message_type == "error":
        args.itype = os.path.join(idir, "dialog-error.svg")
    else:
        sys.exit("Information type not recognized: {}".format(args.message_type))

    if not os.path.exists(args.itype):
        print(f"INFO: The icon path '{args.itype}' does not exist.", file=sys.stderr)

    exit_if_no_gui()

    app = QtWidgets.QApplication(sys.argv)
    Dialog = QtWidgets.QDialog()

    ui = Ui_Dialog()
    ui.setupUi(Dialog, args, message_str)
    Dialog.show()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    timer = QtCore.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    app.exec()


if __name__ == '__main__':
    main()
