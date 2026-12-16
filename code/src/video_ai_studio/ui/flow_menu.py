"""One "Continue with…" control: the registry decides which functions fit the materials."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMenu, QPushButton


def build_flow_menu(parent, text, flow, groups, run):
    """`groups` holds (heading, materials, excluded ids); empty or unusable groups are dropped."""
    menu = QMenu(parent)
    menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    usable = []
    for heading, materials, exclude in groups:
        materials = tuple(materials)
        options = flow.options(materials, exclude=exclude) if materials else []
        if options:
            usable.append((heading, materials, options))
    for heading, materials, options in usable:
        if len(usable) > 1:
            if not menu.isEmpty():
                menu.addSeparator()
            menu.addAction(heading.replace("&", "&&")).setEnabled(False)
        for capability in options:
            action = menu.addAction(text(capability.label).replace("&", "&&"))
            action.setData(capability.id)
            action.triggered.connect(
                lambda _=False, name=capability.id, items=materials: run(name, items)
            )
    return menu


class FlowButton(QPushButton):
    """Ask for the current materials only when pressed, so the menu is never out of date."""

    def __init__(self, text, flow, groups, run, parent=None):
        super().__init__(parent)
        self._text, self._flow, self._groups, self._run = text, flow, groups, run
        self.setAutoDefault(False)
        self.clicked.connect(self._open)

    def menu_now(self):
        return build_flow_menu(self, self._text, self._flow, self._groups(), self._run)

    def usable(self):
        return any(
            materials and self._flow.options(materials, exclude=exclude)
            for _, materials, exclude in self._groups()
        )

    def _open(self):
        menu = self.menu_now()
        if menu.isEmpty():
            menu.deleteLater()
            return
        menu.popup(self.mapToGlobal(self.rect().bottomLeft()))
