"""Kivy widgets and layouts for Melo.

Everything lives in one module on purpose: the widget classes, the KV rules
and their registration order are easy to keep in sync this way, and a single
file keeps the buildozer ``source.include`` list short.
"""

from __future__ import annotations

from kivy.app import App
from kivy.lang import Builder
from kivy.properties import BooleanProperty, NumericProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.recycleboxlayout import RecycleBoxLayout  # noqa: F401 - Factory
from kivy.uix.recycleview import RecycleView  # noqa: F401 - Factory
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.uix.screenmanager import Screen
from kivy.uix.slider import Slider


class TrackRow(RecycleDataViewBehavior, ButtonBehavior, BoxLayout):
    """One row in the library list.

    ``RecycleDataViewBehavior`` only handles view recycling; ``ButtonBehavior``
    is what turns a tap into ``on_release`` (and must come before ``BoxLayout``
    in the bases so its touch handling is part of the MRO).
    """

    index = NumericProperty(0)
    selected = BooleanProperty(False)
    title_text = StringProperty("")
    sub_text = StringProperty("")
    duration_text = StringProperty("")

    def refresh_view_attrs(self, rv, index, data):
        self.index = index
        track = data.get("track")
        self.title_text = track.title if track is not None else ""
        self.sub_text = track.subtitle if track is not None else ""
        self.duration_text = track.duration_text if track is not None else ""
        self.selected = bool(data.get("selected"))
        return super().refresh_view_attrs(rv, index, data)

    def on_release(self):
        App.get_running_app().play_index(self.index)


class OpenNowPlaying(ButtonBehavior, BoxLayout):
    """Tappable area of the mini player that opens the now playing screen."""

    def on_release(self):
        app = App.get_running_app()
        if app is not None:
            app.show_now_playing()


class SeekSlider(Slider):
    """Slider that tells the app when a drag starts and ends."""

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            app = App.get_running_app()
            if app is not None:
                app.begin_seek()
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        app = App.get_running_app()
        if app is not None and app.is_seeking:
            app.finish_seek(self.value)
        return super().on_touch_up(touch)


class LibraryScreen(Screen):
    count_text = StringProperty("")

    def on_enter(self, *_args):
        self.refresh_rows()

    def on_search(self, text: str):
        app = App.get_running_app()
        if app is not None:
            app.on_search(text)

    def refresh_rows(self):
        app = App.get_running_app()
        if app is None or "rv" not in self.ids:
            return
        tracks = app.visible_tracks
        current = app.queue.current
        if tracks:
            self.count_text = f"{len(tracks)} songs"
        else:
            self.count_text = "No music found \u2014 add audio files to your Music folder"
        self.ids.rv.data = [
            {"track": track, "selected": track == current} for track in tracks
        ]


class NowPlayingScreen(Screen):
    pass


KV = """
<MeloLabel@Label>:
    color: app.text
    font_size: sp(15)
    halign: "left"
    valign: "middle"
    text_size: self.size

<MeloButton@Button>:
    background_normal: ""
    background_down: ""
    background_color: app.surface_high
    color: app.text
    font_size: sp(13)
    bold: True
    size_hint_x: None
    size_hint_y: None
    width: dp(88)
    height: dp(44)


<TrackRow>:
    orientation: "horizontal"
    size_hint_y: None
    height: dp(60)
    padding: dp(14), dp(6), dp(12), dp(6)
    spacing: dp(12)
    canvas.before:
        Color:
            rgba: app.surface_high if root.selected else app.surface
        RoundedRectangle:
            pos: self.pos
            size: self.size
            radius: [dp(12), ]
    BoxLayout:
        orientation: "vertical"
        spacing: dp(2)
        MeloLabel:
            text: root.title_text
            bold: root.selected
            color: app.accent if root.selected else app.text
            shorten: True
            shorten_from: "right"
            text_size: self.width, None
        MeloLabel:
            text: root.sub_text
            font_size: sp(12)
            color: app.text_muted
            shorten: True
            shorten_from: "right"
            text_size: self.width, None
    MeloLabel:
        text: root.duration_text
        size_hint_x: None
        width: dp(46)
        font_size: sp(12)
        color: app.text_muted
        halign: "right"
        text_size: self.width, None


<LibraryScreen>:
    name: "library"
    BoxLayout:
        orientation: "vertical"
        padding: dp(14), dp(12), dp(14), dp(8)
        spacing: dp(10)
        BoxLayout:
            size_hint_y: None
            height: dp(38)
            MeloLabel:
                text: "Melo"
                font_size: sp(26)
                bold: True
                color: app.accent
            MeloLabel:
                text: root.count_text
                font_size: sp(12)
                color: app.text_muted
                halign: "right"
        TextInput:
            id: search
            size_hint_y: None
            height: dp(42)
            multiline: False
            hint_text: "Search title, artist, album"
            background_normal: ""
            background_active: ""
            background_color: app.surface_high
            foreground_color: app.text
            hint_text_color: app.text_muted
            cursor_color: app.accent
            font_size: sp(14)
            padding: dp(12), dp(11)
            on_text: root.on_search(self.text)
        RecycleView:
            id: rv
            viewclass: "TrackRow"
            bar_width: dp(3)
            bar_color: app.accent
            scroll_type: ["bars", "content"]
            RecycleBoxLayout:
                orientation: "vertical"
                spacing: dp(6)
                default_size_hint: 1, None
                size_hint_y: None
                height: self.minimum_height
        BoxLayout:
            size_hint_y: None
            height: dp(66)
            spacing: dp(8)
            padding: dp(12), dp(8)
            canvas.before:
                Color:
                    rgba: app.surface_high
                RoundedRectangle:
                    pos: self.pos
                    size: self.size
                    radius: [dp(14), ]
            OpenNowPlaying:
                orientation: "vertical"
                spacing: dp(2)
                MeloLabel:
                    text: app.now_title
                    bold: True
                    shorten: True
                    text_size: self.width, None
                MeloLabel:
                    text: app.now_subtitle
                    font_size: sp(12)
                    color: app.text_muted
                    shorten: True
                    text_size: self.width, None
            MeloButton:
                text: app.play_label
                width: dp(68)
                height: dp(44)
                on_release: app.toggle_play()
            MeloButton:
                text: "Next"
                width: dp(60)
                height: dp(44)
                on_release: app.next_track()


<NowPlayingScreen>:
    name: "now_playing"
    BoxLayout:
        orientation: "vertical"
        padding: dp(18), dp(12), dp(18), dp(16)
        spacing: dp(14)
        BoxLayout:
            size_hint_y: None
            height: dp(40)
            MeloButton:
                text: "Library"
                width: dp(84)
                height: dp(34)
                font_size: sp(12)
                on_release: app.show_library()
            MeloLabel:
                text: "Now playing"
                font_size: sp(12)
                color: app.text_muted
                halign: "center"
            Widget:
                size_hint_x: None
                width: dp(84)
        Image:
            source: app.artwork_source
            fit_mode: "contain"
            canvas.before:
                Color:
                    rgba: app.surface
                RoundedRectangle:
                    pos: self.pos
                    size: self.size
                    radius: [dp(18), ]
        BoxLayout:
            orientation: "vertical"
            size_hint_y: None
            height: dp(54)
            MeloLabel:
                text: app.now_title
                font_size: sp(20)
                bold: True
                halign: "center"
                shorten: True
                text_size: self.width, None
            MeloLabel:
                text: app.now_subtitle
                font_size: sp(13)
                color: app.text_muted
                halign: "center"
                shorten: True
                text_size: self.width, None
        BoxLayout:
            orientation: "vertical"
            size_hint_y: None
            height: dp(50)
            SeekSlider:
                id: seek
                min: 0
                max: 1
                value: app.seek_value
                value_track: True
                value_track_color: app.accent
                value_track_width: dp(3)
                background_width: dp(3)
                cursor_size: dp(16), dp(16)
                on_value: app.preview_seek(self.value)
            BoxLayout:
                size_hint_y: None
                height: dp(16)
                MeloLabel:
                    text: app.position_text
                    font_size: sp(11)
                    color: app.text_muted
                MeloLabel:
                    text: app.duration_text
                    font_size: sp(11)
                    color: app.text_muted
                    halign: "right"
        BoxLayout:
            size_hint_y: None
            height: dp(66)
            spacing: dp(10)
            MeloButton:
                text: "Prev"
                size_hint_x: 1
                height: dp(56)
                on_release: app.prev_track()
            MeloButton:
                text: app.play_label
                size_hint_x: 1.4
                height: dp(56)
                font_size: sp(15)
                background_color: app.accent
                color: (0.04, 0.075, 0.055, 1)
                on_release: app.toggle_play()
            MeloButton:
                text: "Next"
                size_hint_x: 1
                height: dp(56)
                on_release: app.next_track()
        BoxLayout:
            size_hint_y: None
            height: dp(32)
            spacing: dp(10)
            MeloButton:
                text: "Shuffle"
                size_hint_x: 1
                height: dp(30)
                font_size: sp(11)
                color: app.accent if app.shuffle_on else app.text_muted
                on_release: app.toggle_shuffle()
            MeloButton:
                text: app.repeat_label
                size_hint_x: 1
                height: dp(30)
                font_size: sp(11)
                color: app.accent if app.repeat_on else app.text_muted
                on_release: app.cycle_repeat()
"""

Builder.load_string(KV)
