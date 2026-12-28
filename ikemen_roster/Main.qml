import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Dialogs
import QtQuick.Layouts
import QtQuick.Shapes

ApplicationWindow {
    id: root
    required property var backend
    required property url downloadsFolder

    // One accent; everything else is ink blue. All sizes multiply by u so 4K stays readable.
    readonly property color accent: "#ffd60a"
    readonly property color ink: "#0b0d1a"
    readonly property color panel: "#14172b"
    readonly property color raised: "#20243f"
    readonly property color line: "#343a63"
    readonly property color bright: "#f5f6ff"
    readonly property color soft: "#bcc2e6"
    readonly property color warn: "#ffb199"
    readonly property real u: Math.max(1, Math.min(width / 1600, height / 900))
    readonly property string display: "Barlow Condensed"
    readonly property var engine: backend.engineInfo
    readonly property var summary: backend.summary
    readonly property var updates: backend.updateInfo

    property string focusedKey: ""
    property var focused: ({})
    property bool showDownloads: false

    visible: true
    width: 1280; height: 800
    minimumWidth: 1100; minimumHeight: 680
    title: "Ikemen Roster"
    color: ink
    font { family: "Inter"; pixelSize: Math.round(15 * u) }

    function refocus() { grid.forceActiveFocus() }
    function pick(row) {
        focused = backend.model.get(row)
        focusedKey = focused.key || ""
    }
    Connections {
        target: root.backend
        // keep the detail panel in step with downloads, and on the same character when filters change
        function onChanged() {
            const row = root.backend.model.indexOf(root.focusedKey)
            if (row >= 0) root.pick(row)
            else { grid.currentIndex = 0; root.pick(0) }
            if (row >= 0 && grid.currentIndex !== row) grid.currentIndex = row
        }
        function onToast(message) { toast.show(message) }
        function onTrouble(message, key) {
            root.showDownloads = false
            const row = root.backend.model.indexOf(key)
            if (row >= 0) { root.pick(row); grid.currentIndex = row }
            toast.show(message)
            hide.interval = 60000; hide.restart() // the game's own window is in front; keep it up, a click closes it
        }
    }
    Component.onCompleted: { pick(0); refocus() }

    // ---- building blocks -------------------------------------------------------------

    component Label: Text {
        color: root.bright
        font { family: "Inter"; pixelSize: Math.round(15 * root.u) }
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
    component Title: Text {
        color: root.bright
        font { family: root.display; pixelSize: Math.round(24 * root.u); weight: Font.ExtraBold; italic: true; capitalization: Font.AllUppercase }
        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
    component Press: Button {
        id: press
        property bool primary: false
        property real size: 15
        focusPolicy: Qt.StrongFocus
        padding: 0
        leftPadding: 16 * root.u; rightPadding: 16 * root.u
        implicitHeight: Math.round(42 * root.u)
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        contentItem: Text {
            text: press.text
            color: !press.enabled ? "#8b91b8" : press.primary ? root.ink : root.bright
            font { family: press.primary ? root.display : "Inter"; pixelSize: Math.round(press.size * root.u)
                   weight: press.primary ? Font.ExtraBold : Font.DemiBold; italic: press.primary
                   capitalization: press.primary ? Font.AllUppercase : Font.MixedCase }
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
        background: Rectangle {
            color: !press.enabled ? root.panel : press.primary ? (press.hovered ? "#ffe45c" : root.accent)
                                                               : (press.hovered ? root.line : root.raised)
            border { width: press.activeFocus ? 3 * root.u : 0; color: press.primary ? root.bright : root.accent }
            radius: 3 * root.u
            Behavior on color { ColorAnimation { duration: 90 } }
        }
    }
    component Bar: Rectangle {
        property real value: 0
        implicitHeight: 6 * root.u
        color: root.line
        Rectangle {
            width: parent.width * Math.min(1, parent.value); height: parent.height; color: root.accent
            Behavior on width { NumberAnimation { duration: 120 } }
        }
    }
    component Tick: Rectangle {
        property bool on: false
        width: 30 * root.u; height: width; radius: 3 * root.u
        color: on ? root.accent : root.ink
        antialiasing: true
        border { width: 2 * root.u; color: on ? root.accent : root.soft }
        Shape {
            anchors.fill: parent; visible: parent.on
            ShapePath {
                strokeWidth: 4 * root.u; strokeColor: root.ink; fillColor: "transparent"
                capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                startX: 7 * root.u; startY: 15 * root.u
                PathLine { x: 13 * root.u; y: 21 * root.u }
                PathLine { x: 23 * root.u; y: 9 * root.u }
            }
        }
    }
    component Badge: Rectangle {
        property string label
        property bool strong: false
        width: tag.implicitWidth + 14 * root.u; height: 26 * root.u
        color: strong ? root.accent : root.bright
        Text {
            id: tag; anchors.centerIn: parent; text: parent.label; color: root.ink
            font { family: root.display; pixelSize: Math.round(17 * root.u); bold: true; capitalization: Font.AllUppercase }
        }
    }
    // The character's own portrait, or a big initial until it's installed
    component Portrait: Item {
        property string source
        property string name
        clip: true
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0; color: "#2b3160" }
                GradientStop { position: 1; color: "#171a33" }
            }
        }
        Rectangle { // a slash of light across the card
            width: parent.width * 0.34; height: parent.height * 1.6
            x: parent.width * 0.52; y: -parent.height * 0.3
            rotation: 18; color: "#0dffffff"
        }
        Text {
            visible: parent.source === ""
            x: parent.width * 0.06; y: (parent.height - height) / 2
            text: parent.name.charAt(0)
            color: "#5a64ab"
            font { family: root.display; pixelSize: Math.max(1, parent.height * 1.05); weight: Font.ExtraBold; italic: true }
        }
        Image {
            anchors.fill: parent
            visible: parent.source !== ""
            source: parent.source
            fillMode: Image.PreserveAspectCrop; verticalAlignment: Image.AlignTop
            asynchronous: true; smooth: true; mipmap: true
        }
    }

    // ---- layout ------------------------------------------------------------------------

    Item {
        id: content
        anchors.fill: parent
        Keys.onPressed: event => {
            if (event.key === Qt.Key_Slash) search.forceActiveFocus()
            else if (event.key === Qt.Key_F5) { if (installButton.enabled) root.backend.installTicked() }
            else if (event.key === Qt.Key_F6) root.showDownloads = !root.showDownloads
            else if (event.key === Qt.Key_Escape) root.refocus()
            else return
            event.accepted = true
        }

        // top bar
        Rectangle {
            id: top
            width: parent.width; height: Math.round(72 * root.u)
            color: root.panel
            RowLayout {
                anchors { fill: parent; leftMargin: 20 * root.u; rightMargin: 20 * root.u }
                spacing: 12 * root.u
                Title { text: "Ikemen Roster"; font.pixelSize: Math.round(38 * root.u) }
                Item { Layout.fillWidth: true }
                TextField {
                    id: search
                    Layout.preferredWidth: 300 * root.u; Layout.preferredHeight: 42 * root.u
                    leftPadding: 14 * root.u
                    placeholderText: "Search name, game or creator"
                    placeholderTextColor: "#9aa1cc"
                    color: root.bright; selectionColor: root.accent; selectedTextColor: root.ink
                    font { family: "Inter"; pixelSize: Math.round(15 * root.u) }
                    text: root.backend.search
                    onTextEdited: root.backend.setFilter("search", text)
                    background: Rectangle {
                        color: root.ink; radius: 3 * root.u
                        border { width: (search.activeFocus ? 3 : 1) * root.u; color: search.activeFocus ? root.accent : root.line }
                    }
                    Keys.onDownPressed: root.refocus()
                    Keys.onReturnPressed: root.refocus()
                    Keys.onEscapePressed: { root.backend.setFilter("search", ""); root.refocus() }
                    KeyNavigation.right: viewButton
                }
                Press {
                    id: viewButton
                    text: root.backend.listView ? "Show as cards" : "Show as list"
                    onClicked: root.backend.listView = !root.backend.listView
                    KeyNavigation.right: updateButton; KeyNavigation.down: grid; KeyNavigation.left: search
                }
                Press {
                    id: updateButton
                    primary: root.updates.count > 0 || root.updates.restart; size: primary ? 20 : 15
                    text: root.updates.restart ? "Restart" : root.updates.count ? "Updates (" + root.updates.count + ")" : "Updates"
                    onClicked: updater.open()
                    KeyNavigation.right: playButton; KeyNavigation.down: grid
                }
                ColumnLayout {
                    spacing: 0
                    Label { text: "Ikemen GO"; font.weight: Font.DemiBold; Layout.alignment: Qt.AlignRight }
                    Label {
                        Layout.alignment: Qt.AlignRight; color: root.soft
                        text: root.engine.busy ? "Installing" : root.engine.installed ? (root.engine.version || "Installed") : "Not installed"
                    }
                }
                Press {
                    id: playButton
                    primary: true; size: 24
                    leftPadding: 28 * root.u; rightPadding: 28 * root.u
                    text: root.engine.installed ? "Play" : "Install engine"
                    enabled: !root.engine.busy
                    onClicked: root.engine.installed ? root.backend.play() : root.backend.installEngine()
                    KeyNavigation.down: grid; KeyNavigation.left: updateButton
                }
            }
        }

        // filters
        Rectangle {
            id: side
            anchors { left: parent.left; top: top.bottom; bottom: bottom.top }
            width: Math.round(222 * root.u)
            color: root.panel
            ListView {
                id: filters
                anchors { fill: parent; topMargin: 6 * root.u; bottomMargin: tools.height + 16 * root.u }
                clip: true
                model: root.backend.sidebar.length
                currentIndex: 0
                boundsBehavior: Flickable.StopAtBounds
                highlightMoveDuration: 80
                ScrollBar.vertical: ScrollBar { }
                function step(by) {
                    let i = currentIndex + by
                    while (i >= 0 && i < count && root.backend.sidebar[i].heading) i += by
                    if (i >= 0 && i < count) currentIndex = i
                    else if (by > 0) addButton.forceActiveFocus()
                    else search.forceActiveFocus()
                }
                function choose(i) {
                    const row = root.backend.sidebar[i]
                    root.backend.setFilter(row.kind, row.value)
                    // the choices on offer just changed, so find our place again
                    const at = root.backend.sidebar.findIndex(r => r.kind === row.kind && r.value === row.value)
                    currentIndex = Math.max(0, at)
                }
                Keys.onUpPressed: step(-1)
                Keys.onDownPressed: step(1)
                Keys.onRightPressed: root.refocus()
                Keys.onSpacePressed: choose(currentIndex)
                Keys.onReturnPressed: choose(currentIndex)
                delegate: Item {
                    id: filterRow
                    required property int index
                    readonly property var row: root.backend.sidebar[index] || ({})
                    width: ListView.view.width
                    height: Math.round((row.heading ? 40 : 32) * root.u)
                    Title {
                        visible: !!filterRow.row.heading
                        anchors { left: parent.left; leftMargin: 20 * root.u; bottom: parent.bottom; bottomMargin: 4 * root.u }
                        text: filterRow.row.label || ""; font.pixelSize: Math.round(20 * root.u)
                    }
                    Rectangle {
                        visible: !filterRow.row.heading
                        anchors.fill: parent
                        color: hover.hovered ? root.raised : "transparent"
                        border { width: filters.activeFocus && filters.currentIndex === filterRow.index ? 3 * root.u : 0; color: root.accent }
                        Rectangle { visible: !!filterRow.row.active; width: 5 * root.u; height: parent.height; color: root.accent }
                        Label {
                            anchors { left: parent.left; leftMargin: 20 * root.u; right: amount.left; rightMargin: 8 * root.u; verticalCenter: parent.verticalCenter }
                            text: filterRow.row.label || ""
                            color: filterRow.row.active ? root.accent : root.bright
                            font.weight: filterRow.row.active ? Font.DemiBold : Font.Normal
                        }
                        Label {
                            id: amount
                            anchors { right: parent.right; rightMargin: 16 * root.u; verticalCenter: parent.verticalCenter }
                            text: filterRow.row.count === undefined ? "" : filterRow.row.count; color: root.soft
                        }
                        HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: { filters.currentIndex = filterRow.index; filters.choose(filterRow.index) } }
                    }
                }
            }
            Column {
                id: tools
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 12 * root.u }
                spacing: 8 * root.u
                Press {
                    id: addButton
                    width: parent.width; text: "Add my own files"
                    onClicked: fileDialog.open()
                    KeyNavigation.up: filters; KeyNavigation.down: folderButton; KeyNavigation.right: grid
                }
                Press {
                    id: folderButton
                    width: parent.width; text: "Change game folder"
                    onClicked: folderDialog.open()
                    KeyNavigation.right: grid
                }
            }
        }

        // quick picks
        Item {
            id: quick
            anchors { left: side.right; right: detail.left; top: top.bottom }
            height: Math.round(62 * root.u)
            ListView {
                id: picks
                anchors { left: parent.left; right: morePicks.visible ? morePicks.left : selectAll.left; leftMargin: 18 * root.u; rightMargin: 10 * root.u; verticalCenter: parent.verticalCenter }
                height: 42 * root.u
                orientation: ListView.Horizontal; spacing: 8 * root.u; clip: true
                function scroll(by) {
                    glide.to = Math.max(0, Math.min(contentWidth - width, contentX + by))
                    glide.restart()
                }
                NumberAnimation { id: glide; target: picks; property: "contentX"; duration: 160; easing.type: Easing.OutCubic }
                WheelHandler { onWheel: event => picks.scroll(-(event.angleDelta.y || event.angleDelta.x)) }
                boundsBehavior: Flickable.StopAtBounds
                model: root.backend.bundles.length
                Keys.onDownPressed: root.refocus()
                Keys.onUpPressed: search.forceActiveFocus()
                Keys.onRightPressed: { if (currentIndex < count - 1) currentIndex++; else selectAll.forceActiveFocus() }
                Keys.onLeftPressed: { if (currentIndex > 0) currentIndex--; else filters.forceActiveFocus() }
                Keys.onSpacePressed: root.backend.tickBundle(currentIndex)
                Keys.onReturnPressed: root.backend.tickBundle(currentIndex)
                delegate: Rectangle {
                    id: chip
                    required property int index
                    readonly property var bundle: root.backend.bundles[index] || ({})
                    width: chipText.implicitWidth + 28 * root.u; height: ListView.view.height; radius: 3 * root.u
                    opacity: bundle.done ? 0.55 : 1
                    color: bundle.active ? root.accent : chipHover.hovered ? root.line : root.raised
                    border { width: picks.activeFocus && ListView.isCurrentItem ? 3 * root.u : 0; color: bundle.active ? root.bright : root.accent }
                    Label {
                        id: chipText
                        anchors.centerIn: parent; font.weight: Font.DemiBold
                        text: (chip.bundle.name || "") + (chip.bundle.done ? " (installed)" : "  " + (chip.bundle.count || ""))
                        color: chip.bundle.active ? root.ink : root.bright
                    }
                    HoverHandler { id: chipHover; cursorShape: Qt.PointingHandCursor }
                    TapHandler { onTapped: { picks.currentIndex = chip.index; root.backend.tickBundle(chip.index) } }
                }
            }
            Press {
                id: morePicks
                visible: picks.contentWidth > parent.width - selectAll.width - 46 * root.u
                anchors { right: selectAll.left; rightMargin: 8 * root.u; verticalCenter: parent.verticalCenter }
                focusPolicy: Qt.NoFocus // arrow keys already scroll the picks
                text: picks.atXEnd ? "Back" : "More"
                onClicked: picks.scroll(picks.atXEnd ? -picks.contentWidth : picks.width * 0.8)
            }
            Press {
                id: selectAll
                anchors { right: parent.right; rightMargin: 18 * root.u; verticalCenter: parent.verticalCenter }
                enabled: root.summary.canTick
                text: root.summary.allTicked ? "Untick all" : "Select all"
                onClicked: root.backend.tickShown()
                KeyNavigation.left: picks; KeyNavigation.down: grid; KeyNavigation.up: search
            }
        }

        // the roster; one GridView draws both cards and list rows
        GridView {
            id: grid
            readonly property bool rows: root.backend.listView
            readonly property int columns: rows ? 1 : Math.max(2, Math.floor(width / (174 * root.u)))
            anchors { left: side.right; right: detail.left; top: quick.bottom; bottom: bottom.top; leftMargin: 12 * root.u; rightMargin: 6 * root.u }
            clip: true
            topMargin: 4 * root.u; bottomMargin: 12 * root.u
            cellWidth: Math.floor((width - 6 * root.u) / columns)
            cellHeight: Math.round((rows ? 64 : 250) * root.u)
            model: root.backend.model
            keyNavigationEnabled: false
            boundsBehavior: Flickable.StopAtBounds
            cacheBuffer: 600
            ScrollBar.vertical: ScrollBar { }
            onCurrentIndexChanged: if (currentIndex >= 0) root.pick(currentIndex)
            function move(by) {
                currentIndex = Math.max(0, Math.min(count - 1, currentIndex + by))
                positionViewAtIndex(currentIndex, GridView.Contain)
            }
            Keys.onLeftPressed: { if (rows || currentIndex % columns === 0) filters.forceActiveFocus(); else move(-1) }
            Keys.onRightPressed: {
                if (rows || currentIndex % columns === columns - 1 || currentIndex === count - 1) detail.enter()
                else move(1)
            }
            Keys.onUpPressed: { if (currentIndex < columns) picks.forceActiveFocus(); else move(-columns) }
            Keys.onDownPressed: {
                if (Math.floor(currentIndex / columns) < Math.floor((count - 1) / columns)) move(columns)
                else if (installButton.enabled) installButton.forceActiveFocus()  // a greyed-out button can't take the keyboard
            }
            Keys.onSpacePressed: root.backend.toggle(root.focusedKey)
            Keys.onReturnPressed: root.backend.toggle(root.focusedKey)
            Keys.onDeletePressed: if (root.focused.installed) remover.ask(root.focused)
            Keys.onPressed: event => {
                const page = columns * Math.max(1, Math.floor(height / cellHeight))
                if (event.key === Qt.Key_PageDown) move(page)
                else if (event.key === Qt.Key_PageUp) move(-page)
                else if (event.key === Qt.Key_Home) move(-count)
                else if (event.key === Qt.Key_End) move(count)
                else if (event.key === Qt.Key_A && event.modifiers & Qt.ControlModifier) root.backend.tickShown()
                else return
                event.accepted = true
            }
            delegate: Item {
                id: cell
                required property int index
                required property var model
                readonly property bool current: GridView.isCurrentItem
                readonly property bool canTick: !model.local && (!model.installed || model.update)
                width: grid.cellWidth; height: grid.cellHeight
                z: current ? 2 : 1
                Rectangle {
                    id: face
                    anchors { fill: parent; margins: (grid.rows ? 3 : 6) * root.u }
                    color: cell.model.ticked ? "#2f3044" : root.panel
                    scale: cell.current && grid.activeFocus && !grid.rows ? 1.03 : 1
                    Behavior on scale { NumberAnimation { duration: 130; easing.type: Easing.OutCubic } }

                    Portrait {
                        id: art
                        x: 0; y: 0
                        width: grid.rows ? parent.height : parent.width
                        height: grid.rows ? parent.height : parent.height - 92 * root.u
                        source: cell.model.portrait; name: cell.model.name
                    }
                    Column {
                        visible: !grid.rows
                        anchors { left: parent.left; right: parent.right; top: art.bottom; margins: 10 * root.u; topMargin: 6 * root.u }
                        spacing: 1 * root.u
                        Title {
                            width: parent.width; height: 29 * root.u; text: cell.model.name; verticalAlignment: Text.AlignVCenter
                            font.pixelSize: Math.round(23 * root.u); fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.round(17 * root.u)
                        }
                        Row {
                            width: parent.width; spacing: 6 * root.u
                            Label { width: parent.width - megabytes.width - parent.spacing; text: cell.model.creator; color: root.soft }
                            Label { id: megabytes; text: cell.model.sizeText; color: root.soft }
                        }
                        Label { width: parent.width; text: cell.model.game; color: root.soft }
                    }
                    RowLayout {
                        visible: grid.rows
                        anchors { left: art.right; right: tick.left; leftMargin: 14 * root.u; rightMargin: 14 * root.u; verticalCenter: parent.verticalCenter }
                        spacing: 12 * root.u
                        Title { Layout.fillWidth: true; Layout.preferredWidth: 180; text: cell.model.name; font.pixelSize: Math.round(23 * root.u) }
                        Badge { visible: cell.model.update; label: "Update"; strong: true }
                        Badge { visible: cell.model.installed && !cell.model.update; label: "Installed" }
                        Label { Layout.preferredWidth: 100 * root.u; text: cell.model.creator; color: root.soft }
                        Label { Layout.preferredWidth: 128 * root.u; text: cell.model.game; color: root.soft }
                        Label { Layout.preferredWidth: 66 * root.u; text: cell.model.sizeText.replace(/.*, /, ""); color: root.soft; horizontalAlignment: Text.AlignRight }
                    }
                    Badge {
                        visible: !grid.rows && (cell.model.installed || cell.model.update)
                        label: cell.model.update ? "Update" : "Installed"; strong: cell.model.update
                        anchors { left: parent.left; top: parent.top }
                    }
                    Tick {
                        id: tick
                        opacity: cell.canTick ? 1 : 0
                        on: cell.model.ticked
                        anchors { right: parent.right; rightMargin: 8 * root.u; top: parent.top; topMargin: grid.rows ? (parent.height - height) / 2 : 8 * root.u }
                    }
                    Bar {
                        visible: cell.model.busy; value: cell.model.progress
                        anchors { left: art.left; right: grid.rows ? parent.right : art.right; bottom: grid.rows ? parent.bottom : art.bottom }
                    }
                    Rectangle {
                        anchors.fill: parent; color: "transparent"
                        border {
                            width: cell.current || cell.model.ticked ? (cell.current && grid.activeFocus ? 4 : 2) * root.u : 0
                            color: cell.model.ticked || (cell.current && grid.activeFocus) ? root.accent : root.soft
                        }
                    }
                    HoverHandler { cursorShape: Qt.PointingHandCursor }
                    TapHandler {
                        onTapped: { grid.currentIndex = cell.index; root.refocus(); root.backend.toggle(cell.model.key) }
                    }
                }
            }
            Column {
                visible: grid.count === 0
                anchors.centerIn: parent
                spacing: 14 * root.u
                Title { anchors.horizontalCenter: parent.horizontalCenter; text: "No characters here"; font.pixelSize: Math.round(34 * root.u) }
                Label { anchors.horizontalCenter: parent.horizontalCenter; text: "Nothing matches your search and filters."; color: root.soft }
                Press { anchors.horizontalCenter: parent.horizontalCenter; text: "Show everyone"; onClicked: { root.backend.clearFilters(); root.refocus() } }
            }
        }

        // the highlighted character, or the downloads
        Rectangle {
            id: detail
            anchors { right: parent.right; top: top.bottom; bottom: bottom.top }
            width: Math.round(292 * root.u)
            color: root.panel
            function enter() {
                if (root.showDownloads) { jobs.forceActiveFocus(); return }
                for (const b of [mainAction, pageAction, removeAction]) if (b.visible && b.enabled) { b.forceActiveFocus(); return }
            }
            Row {
                id: tabs
                width: parent.width; height: Math.round(48 * root.u)
                Repeater {
                    model: ["Fighter", "Downloads" + (root.summary.active ? " (" + root.summary.active + ")" : root.summary.failed ? " (!)" : "")]
                    Item {
                        id: tab
                        required property string modelData
                        required property int index
                        readonly property bool on: (index === 1) === root.showDownloads
                        width: tabs.width / 2; height: tabs.height
                        Title { anchors.centerIn: parent; text: tab.modelData; font.pixelSize: Math.round(21 * root.u); color: tab.on ? root.accent : root.soft }
                        Rectangle { visible: tab.on; anchors.bottom: parent.bottom; width: parent.width; height: 4 * root.u; color: root.accent }
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                        TapHandler { onTapped: root.showDownloads = tab.index === 1 }
                    }
                }
            }
            Item {
                visible: !root.showDownloads && root.focusedKey !== ""
                anchors { left: parent.left; right: parent.right; top: tabs.bottom; bottom: parent.bottom }
                Portrait {
                    id: hero
                    width: parent.width; height: Math.min(parent.height - facts.implicitHeight - 24 * root.u, width * 1.1)
                    source: root.focused.portrait || ""; name: root.focused.name || " "
                }
                Column {
                    id: facts
                    anchors { left: parent.left; right: parent.right; top: hero.bottom; margins: 18 * root.u; topMargin: 10 * root.u }
                    spacing: 6 * root.u
                    Title {
                        id: heroName
                        width: parent.width; text: root.focused.name || ""
                        font.pixelSize: Math.round(36 * root.u); fontSizeMode: Text.HorizontalFit; minimumPixelSize: Math.round(24 * root.u)
                        transform: Translate { id: slide }
                        onTextChanged: arrive.restart()
                        NumberAnimation { id: arrive; target: slide; property: "x"; from: 26; to: 0; duration: 180; easing.type: Easing.OutCubic }
                    }
                    Repeater {
                        model: [["Creator", root.focused.creator], ["From", root.focused.origin || root.focused.game], ["Style", root.focused.style],
                                ["Made for", root.focused.engine], ["Size", root.focused.sizeText]].filter(f => f[1])
                        Row {
                            id: fact
                            required property var modelData
                            width: facts.width
                            Label { width: 82 * root.u; text: fact.modelData[0]; color: root.soft }
                            Label { width: parent.width - 82 * root.u; text: fact.modelData[1]; wrapMode: Text.Wrap; maximumLineCount: 2 }
                        }
                    }
                    Label {
                        width: parent.width; wrapMode: Text.Wrap; maximumLineCount: 6
                        visible: text !== ""; text: root.focused.text || ""
                        color: root.focused.error ? root.warn : root.accent
                    }
                    Item { width: 1; height: 2 * root.u }
                    Press {
                        id: mainAction
                        width: parent.width; primary: true; size: 22
                        visible: !root.focused.local && (!root.focused.installed || !!root.focused.update || !!root.focused.busy)
                        text: root.focused.busy ? "Cancel" : root.focused.error ? "Retry" : root.focused.update ? "Update now" : root.focused.ticked ? "Untick" : "Tick"
                        onClicked: root.focused.busy ? root.backend.cancel(root.focusedKey)
                                 : root.focused.error || root.focused.update ? root.backend.install([root.focusedKey])
                                 : root.backend.toggle(root.focusedKey)
                        KeyNavigation.left: grid; KeyNavigation.down: pageAction
                    }
                    Row {
                        width: parent.width; spacing: 8 * root.u
                        Press {
                            id: pageAction
                            visible: !root.focused.local
                            width: removeAction.visible ? (parent.width - parent.spacing) / 2 : parent.width
                            text: "Creator's page"; leftPadding: 4; rightPadding: 4
                            onClicked: root.backend.openPage(root.focusedKey)
                            KeyNavigation.left: grid; KeyNavigation.right: removeAction; KeyNavigation.up: mainAction; KeyNavigation.down: installButton
                        }
                        Press {
                            id: removeAction
                            visible: !!root.focused.installed && !root.focused.busy
                            width: pageAction.visible ? (parent.width - parent.spacing) / 2 : parent.width
                            text: "Remove"
                            onClicked: remover.ask(root.focused)
                            KeyNavigation.left: pageAction.visible ? pageAction : grid; KeyNavigation.up: mainAction; KeyNavigation.down: installButton
                        }
                    }
                }
            }
            ListView {
                id: jobs
                visible: root.showDownloads
                anchors { left: parent.left; right: parent.right; top: tabs.bottom; bottom: clearButton.top; margins: 10 * root.u }
                clip: true; spacing: 8 * root.u
                boundsBehavior: Flickable.StopAtBounds
                model: root.backend.downloads.length
                Keys.onLeftPressed: root.refocus()
                ScrollBar.vertical: ScrollBar { }
                function act() {
                    const j = root.backend.downloads[currentIndex]
                    if (!j) return
                    if (j.busy || j.watching) root.backend.cancel(j.key)
                    else if (j.error) root.backend.retry(j.key)
                }
                Keys.onSpacePressed: act()
                Keys.onReturnPressed: act()
                delegate: Rectangle {
                    id: job
                    required property int index
                    readonly property var row: root.backend.downloads[index] || ({})
                    width: ListView.view.width; height: jobColumn.implicitHeight + 20 * root.u
                    color: root.ink
                    border { width: jobs.activeFocus && ListView.isCurrentItem ? 3 * root.u : 0; color: root.accent }
                    Column {
                        id: jobColumn
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 * root.u }
                        spacing: 6 * root.u
                        Title { width: parent.width; text: job.row.name || ""; font.pixelSize: Math.round(21 * root.u) }
                        Label {
                            width: parent.width; wrapMode: Text.Wrap; text: job.row.text || ""
                            color: job.row.error ? root.warn : job.row.watching ? root.accent : root.soft
                        }
                        Bar { width: parent.width; visible: !!job.row.busy; value: job.row.progress || 0 }
                        Row {
                            spacing: 8 * root.u; visible: !job.row.finished
                            Press { visible: !!(job.row.busy || job.row.watching); text: "Cancel"; onClicked: root.backend.cancel(job.row.key) }
                            Press { visible: !!job.row.error; text: String(job.row.key).startsWith("file:") ? "Dismiss" : "Retry"; onClicked: root.backend.retry(job.row.key) }
                            Press { visible: !!job.row.error && !!job.row.web; text: "Use browser"; onClicked: root.backend.useBrowser(job.row.key) }
                        }
                    }
                }
                Label {
                    visible: jobs.count === 0
                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 * root.u }
                    wrapMode: Text.Wrap; color: root.soft
                    text: "Nothing downloading. Tick some characters, then press Install."
                }
            }
            Press {
                id: clearButton
                visible: root.showDownloads
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 10 * root.u }
                text: "Clear finished"
                onClicked: root.backend.clearFinished()
            }
        }

        // what's about to be installed
        Rectangle {
            id: bottom
            anchors.bottom: parent.bottom
            width: parent.width; height: Math.round(84 * root.u)
            color: root.raised
            Rectangle { width: parent.width; height: 3 * root.u; color: root.summary.ticked ? root.accent : root.line; Behavior on color { ColorAnimation { duration: 150 } } }
            RowLayout {
                anchors { fill: parent; leftMargin: 20 * root.u; rightMargin: 20 * root.u; topMargin: 3 * root.u }
                spacing: 14 * root.u
                Title { text: root.summary.ticked; font.pixelSize: Math.round(54 * root.u); color: root.summary.ticked ? root.accent : root.soft }
                ColumnLayout {
                    spacing: 2 * root.u
                    Title { text: "ticked"; font.pixelSize: Math.round(24 * root.u) }
                    Label { text: root.summary.ticked ? root.summary.size + " to download" : "Tick characters to install them"; color: root.soft }
                }
                Item { Layout.fillWidth: true }
                Label { text: root.summary.installed + " of " + root.summary.total + " installed"; color: root.soft }
                Press {
                    visible: root.summary.ticked > 0
                    text: "Clear ticks"
                    onClicked: root.backend.untickAll()
                    KeyNavigation.right: installButton; KeyNavigation.up: grid
                }
                Press {
                    id: installButton
                    Layout.preferredWidth: 292 * root.u - 40 * root.u; Layout.preferredHeight: 58 * root.u
                    primary: true; size: 32
                    enabled: root.summary.ticked > 0
                    text: root.summary.ticked ? "Install " + root.summary.ticked : "Install"
                    onClicked: { root.showDownloads = true; root.backend.installTicked(); root.refocus() }
                    Keys.onUpPressed: root.refocus()
                }
            }
        }
    }

    Shortcut { sequence: "Ctrl+F"; onActivated: { search.forceActiveFocus(); search.selectAll() } }

    DropArea {
        anchors.fill: parent
        onEntered: drag => drag.accepted = drag.hasUrls
        onDropped: drop => { root.showDownloads = true; root.backend.addArchives(drop.urls) }
        Rectangle {
            anchors.fill: parent; visible: parent.containsDrag; color: "#e60b0d1a"
            border { width: 6 * root.u; color: root.accent }
            Title { anchors.centerIn: parent; text: "Drop to add these characters"; font.pixelSize: Math.round(44 * root.u) }
        }
    }

    FileDialog {
        id: fileDialog
        title: "Choose character archives"
        currentFolder: root.downloadsFolder
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Character archives (*.zip *.7z *.rar *.ZIP *.RAR)", "All files (*)"]
        onAccepted: { root.showDownloads = true; root.backend.addArchives(selectedFiles) }
    }
    FolderDialog {
        id: folderDialog
        title: "Choose where Ikemen GO lives"
        onAccepted: root.backend.setFolder(selectedFolder)
    }

    Popup {
        id: remover
        property var who: ({})
        function ask(row) { who = row; open(); keepButton.forceActiveFocus() }
        anchors.centerIn: Overlay.overlay
        width: 460 * root.u; padding: 26 * root.u
        modal: true; focus: true
        onClosed: root.refocus()
        Overlay.modal: Rectangle { color: "#b3050610" }
        background: Rectangle { color: root.panel; border { width: 2 * root.u; color: root.line } }
        contentItem: Column {
            spacing: 14 * root.u
            Title { width: parent.width; text: "Remove " + (remover.who.name || "") + "?"; font.pixelSize: Math.round(34 * root.u) }
            Label {
                width: parent.width; wrapMode: Text.Wrap; color: root.soft
                text: remover.who.local ? "This deletes the character's folder. The app can't download this one again, so keep a copy if you want it back."
                                        : "This deletes the character's folder and takes it off the select screen. You can install it again later."
            }
            Row {
                spacing: 10 * root.u
                Press { id: keepButton; text: "Keep"; onClicked: remover.close(); KeyNavigation.right: deleteButton }
                Press { id: deleteButton; text: "Remove"; primary: true; size: 20; onClicked: { root.backend.remove(remover.who.key); remover.close() } }
            }
        }
    }

    component UpdateRow: RowLayout {
        id: updateRow
        property string name
        property string detail
        property bool warning: false
        property var job: ({})
        property alias button: actButton.text
        property alias act: actButton
        signal pressed()
        width: parent ? parent.width : 0
        spacing: 14 * root.u
        ColumnLayout {
            Layout.fillWidth: true; spacing: 4 * root.u
            Title { Layout.fillWidth: true; text: updateRow.name }
            Label { Layout.fillWidth: true; wrapMode: Text.Wrap; text: updateRow.detail; color: updateRow.warning ? root.warn : root.soft }
            Bar { Layout.fillWidth: true; visible: !!updateRow.job.busy; value: updateRow.job.progress || 0 }
        }
        Press { id: actButton; primary: true; size: 20; visible: text !== ""; onClicked: updateRow.pressed() }
    }
    Popup {
        id: updater
        readonly property var info: root.updates
        readonly property var buttons: [appRow.act, engineRow.act, charactersRow.act, olderButton, againButton, closeButton]
        function step(by) {
            const usable = buttons.filter(b => b.visible && b.enabled)
            const at = usable.findIndex(b => b.activeFocus)
            usable[Math.max(0, Math.min(usable.length - 1, at + by))].forceActiveFocus()
        }
        anchors.centerIn: Overlay.overlay
        width: 600 * root.u; padding: 26 * root.u
        modal: true; focus: true
        onOpened: (buttons.find(b => b.visible && b.primary) || closeButton).forceActiveFocus()
        onClosed: root.refocus()
        Overlay.modal: Rectangle { color: "#b3050610" }
        background: Rectangle { color: root.panel; border { width: 2 * root.u; color: root.line } }
        contentItem: Column {
            spacing: 20 * root.u
            Keys.onUpPressed: updater.step(-1)
            Keys.onLeftPressed: updater.step(-1)
            Keys.onDownPressed: updater.step(1)
            Keys.onRightPressed: updater.step(1)
            Title { text: "Updates"; font.pixelSize: Math.round(34 * root.u) }
            UpdateRow {
                id: appRow
                visible: updater.info.app !== "" || updater.info.restart
                name: "Ikemen Roster " + (updater.info.restart ? "" : updater.info.app)
                job: updater.info.appJob
                warning: !!job.error
                detail: updater.info.restart ? "The other version is in place. Restart the app to use it."
                      : job.busy || job.error ? job.text
                      : updater.info.canInstallApp ? "You have " + updater.info.version + ". The old version is kept, so you can go back."
                      : "You have " + updater.info.version + ", run from source. Update it with git pull, or get the AppImage."
                button: updater.info.restart ? "Restart now" : job.busy ? "" : updater.info.canInstallApp ? (job.error ? "Retry" : "Update") : "Open page"
                onPressed: updater.info.restart ? root.backend.restart() : root.backend.updateApp()
            }
            UpdateRow {
                id: engineRow
                visible: updater.info.engine !== ""
                name: "Ikemen GO " + updater.info.engine
                job: root.engine
                warning: !!job.error
                detail: job.busy || job.error ? job.text : "You have " + root.engine.version + ". Your characters, stages, saves and select screen list are kept."
                button: job.busy ? "" : job.error ? "Retry" : "Update"
                onPressed: root.backend.installEngine()
            }
            UpdateRow {
                id: charactersRow
                visible: updater.info.characters > 0
                name: updater.info.characters + (updater.info.characters === 1 ? " character" : " characters")
                detail: "The creators have published newer files."
                button: "Update all"
                onPressed: { root.showDownloads = true; root.backend.updateAll(); updater.close() }
            }
            Label { visible: text !== ""; width: parent.width; wrapMode: Text.Wrap; color: root.soft; text: updater.info.status }
            Row {
                spacing: 10 * root.u
                Press { id: olderButton; visible: updater.info.older !== "" && !updater.info.appJob.busy; text: "Go back to " + updater.info.older; onClicked: root.backend.rollBack() }
                Press { id: againButton; text: "Check again"; enabled: !updater.info.checking; onClicked: root.backend.checkUpdates() }
                Press { id: closeButton; text: "Close"; onClicked: updater.close() }
            }
        }
    }

    Rectangle {
        id: toast
        function show(message) { toastText.text = message; opacity = 1; hide.interval = 3000 + message.length * 60; hide.restart() }
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 104 * root.u }
        width: Math.min(toastText.implicitWidth, 620 * root.u) + 40 * root.u; height: toastText.height + 28 * root.u
        color: root.bright; opacity: 0; visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 160 } }
        Label { id: toastText; anchors.centerIn: parent; width: Math.min(implicitWidth, 620 * root.u); wrapMode: Text.Wrap; color: root.ink; font.weight: Font.DemiBold }
        TapHandler { onTapped: toast.opacity = 0 }
        Timer { id: hide; onTriggered: toast.opacity = 0 }
    }
}
