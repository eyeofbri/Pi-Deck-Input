#!/usr/bin/env python3
"""GTK3 control center, running as the desktop user."""
import sys, os, subprocess, tomllib, json, urllib.request, threading, re, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core import settings as s
from core.actions import NAMES
from core.live import request, request_tune, tuning, TUNING
from gui.config_io import encode, validate, restore_tuning_fields
from gui import profile_badge as badge
from gui import updater
import gi
gi.require_version('Gtk','3.0')
from gi.repository import GLib
# GTK3 Wayland uses the program name to identify the running toplevel.
# Match the existing installed pi-deck-input.desktop and themed icon.
GLib.set_prgname('pi-deck-input')
GLib.set_application_name('Pi-Deck-Input')
from gi.repository import Gtk, Gio, GdkPixbuf, Gdk, Pango
CFG=Path('/etc/pi-deck-input/config.local.toml')
AUTO=Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config')))/'autostart/pi-deck-input-tray.desktop'
ICON=str(ROOT/'assets/pi-deck-input.png')
VERSION=(0,8,2)
# Scoped GTK3 styling: native dialogs and the desktop theme remain untouched.
STYLE = b"""
.pi-deck { background-color: #171d22; color: #e7eef2; }
.pi-deck label { color: #e7eef2; }
.pi-deck .deck-header, .pi-deck .deck-footer { background-color: #222c33; border-radius: 6px; padding: 8px; }
.pi-deck .deck-title { font-size: 19px; font-weight: bold; color: #55e4df; }
.pi-deck .deck-muted { color: #b0c0c9; font-size: 11px; }
.pi-deck .deck-section { font-weight: bold; color: #55e4df; font-size: 13px; }
.pi-deck notebook > header { background-color: #222c33; }
.pi-deck notebook > header tab { padding: 5px 9px; min-height: 25px; }
.pi-deck notebook > header tab:checked { background-color: #34434b; box-shadow: inset 0 -2px #55e4df; }
.pi-deck notebook > stack, .pi-deck viewport { background-color: #171d22; }
.pi-deck button, .pi-deck entry, .pi-deck spinbutton, .pi-deck combobox button { min-height: 30px; }
.pi-deck button { background-image: none; background-color: #303e47; color: #e7eef2; border-color: #53636d; }
.pi-deck button:hover { background-color: #40535e; }
.pi-deck button:disabled { opacity: 0.55; }
.pi-deck button label { color: inherit; }
.pi-deck entry, .pi-deck spinbutton { background-color: #202a31; color: #e7eef2; border-color: #53636d; }
.pi-deck .deck-primary { background-color: #55e4df; color: #10282a; font-weight: bold; }
.pi-deck .deck-primary:hover { background-color: #8ef2ed; }
.pi-deck .deck-update { background-color: #eac34d; color: #201c0e; font-weight: bold; }
.pi-deck .deck-red { color: #ff8585; }
.pi-deck .deck-blue { color: #81b9f6; }
.pi-deck .deck-quick { border-color: #eac34d; }
.pi-deck .deck-online { color: #75dfa0; }
.pi-deck .deck-offline { color: #ffd078; }
.pi-deck .deck-danger { color: #ffaaaa; }
.pi-deck separator { background-color: #3b4a54; min-height: 1px; }
.pi-deck label link { color: #55e4df; }
.pi-deck scrollbar.vertical { background-color: #11171c; border: none; min-width: 16px; }
.pi-deck scrollbar.vertical trough { background-color: #11171c; min-width: 16px; }
.pi-deck scrollbar.vertical slider { background-color: #70848e; border: 1px solid #11171c; border-radius: 8px; min-width: 14px; min-height: 36px; }
.pi-deck scrollbar.vertical slider:hover, .pi-deck scrollbar.vertical slider:active { background-color: #55e4df; }
"""

def style(widget, name):
    widget.get_style_context().add_class(name)
    return widget

def scroll_page(child):
    """Keep a visible vertical scrollbar whenever the page overflows."""
    sc = Gtk.ScrolledWindow()
    sc.set_overlay_scrolling(False)
    sc.set_kinetic_scrolling(True)
    sc.set_capture_button_press(True)
    sc.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    sc.add(child)
    # Native GTK handles real touch events. Some HDMI touch controllers and
    # styluses emit pointer drags instead; allow those on non-control content.
    viewport=sc.get_child()
    drag=Gtk.GestureDrag.new(viewport); drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
    origin=[None]
    interactive=(Gtk.Button,Gtk.Entry,Gtk.Range,Gtk.Switch,Gtk.ComboBox,Gtk.SpinButton)
    def on_control(widget,x,y):
        # Hit-test mapped descendants, including no-window widgets.
        if not widget.get_mapped(): return False
        if isinstance(widget,interactive):
            point=viewport.translate_coordinates(widget,int(x),int(y))
            if not point or (len(point)==3 and not point[0]): return False
            px,py=point[-2:]; return 0<=px<widget.get_allocated_width() and 0<=py<widget.get_allocated_height()
        return isinstance(widget,Gtk.Container) and any(on_control(w,x,y) for w in widget.get_children())
    def begin(g,x,y):
        origin[0]=None
        event=g.get_last_event(g.get_current_sequence())
        if (event and event.type==Gdk.EventType.TOUCH_BEGIN) or on_control(child,x,y):
            g.set_state(Gtk.EventSequenceState.DENIED); return
        adj=sc.get_vadjustment()
        if adj.get_upper()-adj.get_page_size()<=adj.get_lower(): g.set_state(Gtk.EventSequenceState.DENIED); return
        origin[0]=adj.get_value()
    def move(g,dx,dy):
        if origin[0] is None or abs(dy)<8 or abs(dy)<abs(dx): return
        g.set_state(Gtk.EventSequenceState.CLAIMED)
        adj=sc.get_vadjustment(); adj.set_value(max(adj.get_lower(),min(adj.get_upper()-adj.get_page_size(),origin[0]-dy)))
    drag.connect('drag-begin',begin); drag.connect('drag-update',move)
    sc.content_drag=drag  # keep the controller alive for the page lifetime
    return sc

CHORD_LABELS = {
    'none': 'Disabled',
    'joystick_l': 'Joystick press + Dual L Red & Blue',
    'joystick_r': 'Joystick press + Dual R Red & Blue',
    'scroll_l': 'Scroll press + Dual L Red & Blue',
    'scroll_r': 'Scroll press + Dual R Red & Blue',
}
def admin(action,text=None):
    return subprocess.run(['/usr/bin/pkexec',('/usr/local/libexec/pi-deck-input-admin' if action in ('uninstall','update','rollback') else '/usr/local/libexec/pi-deck-input-control'),action],input=text or '',text=True,capture_output=True,check=True)
def read():
    return tomllib.loads(CFG.read_text()) if CFG.exists() else {}
def effective(): return s.load(ROOT)
def tray_enabled(): return AUTO.exists()
def set_tray(enabled):
    if enabled:
        AUTO.parent.mkdir(parents=True,exist_ok=True); AUTO.write_bytes((ROOT/'gui/pi-deck-input-tray.desktop').read_bytes())
        subprocess.Popen([sys.executable,str(ROOT/'gui/app.py'),'--tray'])
    else: AUTO.unlink(missing_ok=True)
def dialog(parent,message,error=False):
    d=Gtk.MessageDialog(transient_for=parent,modal=bool(parent),message_type=Gtk.MessageType.ERROR if error else Gtk.MessageType.INFO,buttons=Gtk.ButtonsType.OK,text=message); d.run(); d.destroy()
def confirm(parent,message):
    d=Gtk.MessageDialog(transient_for=parent,modal=bool(parent),message_type=Gtk.MessageType.QUESTION,buttons=Gtk.ButtonsType.OK_CANCEL,text=message); result=d.run(); d.destroy(); return result==Gtk.ResponseType.OK

def save(data):
    text=encode(data); validate(text,ROOT); return admin('save',text).stdout.strip()

def failure(exc): return getattr(exc,'stderr',None) or str(exc)

class Window(Gtk.ApplicationWindow):
    def __init__(self,app):
        super().__init__(application=app,title='Pi-Deck-Input • Control Center'); self.set_default_size(850,480); self.set_icon_from_file(ICON)
        style(self, "pi-deck")
        provider=Gtk.CssProvider(); provider.load_from_data(STYLE)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.values=effective(); self.fields=[]; self.tuning_setters={}; self.restoring_tuning=False; self.prefs=updater.preferences(); self.preview_timer=None; self.checking=False; self.closed=False
        outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); outer.set_border_width(12); self.add(outer)
        head=style(Gtk.Box(spacing=12),'deck-header')
        head.pack_start(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(ICON,40,40,True)),False,False,0)
        identity=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=1)
        identity.pack_start(style(Gtk.Label(label='Pi-Deck-Input',xalign=0),'deck-title'),False,False,0)
        identity.pack_start(style(Gtk.Label(label='CONTROL CENTER  /  v'+'.'.join(map(str,VERSION)),xalign=0),'deck-muted'),False,False,0)
        head.pack_start(identity,True,True,0)
        self.active=Gtk.Label(label='Profile: —'); self.active.set_xalign(1)
        quick=style(Gtk.Button(label='Next profile'),'deck-quick'); quick.connect('clicked',self.next_profile)
        head.pack_end(quick,False,False,0); head.pack_end(self.active,False,False,0)
        head.pack_end(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),False,False,0)
        self.update_button=style(Gtk.Button(),"deck-update"); self.update_button.set_no_show_all(True); self.update_button.connect("clicked",self.offer_update); head.pack_end(self.update_button,False,False,0)
        outer.pack_start(head,False,False,0)
        def heading(box,text):
            if box.get_children(): box.pack_start(Gtk.Separator(),False,False,5)
            label=style(Gtk.Label(label=text,xalign=0),'deck-section'); box.pack_start(label,False,False,3)
        book=Gtk.Notebook(); outer.pack_start(book,True,True,0)
        def page(name):
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); box.set_border_width(12); sc=scroll_page(box); book.append_page(sc,Gtk.Label(label=name)); return box
        def field(box,section,key,label,options=None,device=None):
            runtime,default,lo,hi=s.SCHEMA[section][key]; value=self.values[runtime]
            row=Gtk.Box(spacing=8)
            if device is not None:
                title=style(Gtk.Label(label=device,xalign=0),'deck-section'); title.set_size_request(135,-1); row.pack_start(title,False,False,0)
                caption=Gtk.Label(label=label,xalign=1)
                if label in ('Red','Blue'): style(caption,'deck-'+label.lower())
                row.pack_start(caption,True,True,0)
            else:
                caption=Gtk.Label(label=label,xalign=0)
                if section in ('joystick','scroll') and key in TUNING: caption.set_size_request(155,-1); row.pack_start(caption,False,False,0)
                else: row.pack_start(caption,True,True,0)
            if section in ('joystick','scroll') and key in TUNING:
                # Explicit buttons guarantee [-] value [+] on every GTK theme.
                integer=isinstance(default,int); step=1 if integer else .05
                adj=Gtk.Adjustment(value=value,lower=lo,upper=hi,step_increment=step,page_increment=step*10,page_size=0)
                scale=Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL,adjustment=adj); scale.set_draw_value(False); scale.set_round_digits(0 if integer else 2); scale.set_hexpand(True); scale.set_size_request(100,-1)
                row.pack_start(scale,True,True,0)
                w=Gtk.Box(spacing=3); entry=Gtk.Entry(); entry.set_width_chars(6); entry.set_max_width_chars(7)
                entry.set_alignment(.5); entry.set_input_purpose(Gtk.InputPurpose.NUMBER)
                def fmt(v): return str(int(round(v))) if integer else f'{v:.2f}'
                entry.set_text(fmt(value)); editing=False
                def getter():
                    try: n=int(entry.get_text()) if integer else float(entry.get_text())
                    except ValueError: raise ValueError(label+' requires a number')
                    if not lo<=n<=hi: raise ValueError(f'{label} must be between {lo} and {hi}')
                    return n
                def typed(*_):
                    nonlocal editing
                    try: n=getter()
                    except ValueError: return
                    editing=True
                    try: adj.set_value(n)
                    finally: editing=False
                    self.schedule_preview()
                def adjusted(*_):
                    if not editing:
                        entry.handler_block(entry_handler)
                        try: entry.set_text(fmt(adj.get_value()))
                        finally: entry.handler_unblock(entry_handler)
                    self.schedule_preview()
                minus=Gtk.Button(label='−'); plus=Gtk.Button(label='+')
                minus.set_tooltip_text('Decrease '+label); plus.set_tooltip_text('Increase '+label)
                def bump(delta):
                    n=max(lo,min(hi,adj.get_value()+delta)); adj.set_value(n)
                    if entry.get_text()!=fmt(n): entry.set_text(fmt(n))
                minus.connect('clicked',lambda _:bump(-step)); plus.connect('clicked',lambda _:bump(step))
                w.pack_start(minus,False,False,0); w.pack_start(entry,False,False,0); w.pack_start(plus,False,False,0)
                entry_handler=entry.connect('changed',typed); adj.connect('value-changed',adjusted)
                def restore_value(n):
                    adj.set_value(n)
                    # Also replace invalid/unfinished text if adjustment was unchanged.
                    entry.handler_block(entry_handler)
                    try: entry.set_text(str(n) if not integer else str(int(n)))
                    finally: entry.handler_unblock(entry_handler)
                self.tuning_setters[key]=restore_value
            elif options:
                w=Gtk.ComboBoxText(); [w.append(x, CHORD_LABELS[x] if key == 'chord' else badge.label(x) if section == 'profiles' and key == 'active' else x.replace('_',' ').title()) for x in options]; w.set_active_id(value); getter=w.get_active_id
            elif isinstance(default,bool):
                w=Gtk.Switch(); w.set_active(value); getter=w.get_active
            elif isinstance(default,str):
                w=Gtk.Entry(); w.set_text(value); getter=w.get_text
            else:
                w=Gtk.SpinButton.new_with_range(lo,hi,1 if isinstance(default,int) else .05); w.set_digits(0 if isinstance(default,int) else 2); w.set_value(value); getter=w.get_value_as_int if isinstance(default,int) else w.get_value
            if device is not None: w.set_size_request(220,-1)
            row.pack_end(w,False,False,0); box.pack_start(row,False,False,0); self.fields.append((section,key,getter,value))
        p=page('Pointer')
        hint=Gtk.Label(xalign=0); hint.set_markup('<span foreground="#55e4df"><b>LIVE TUNING:</b></span> Preview adjustments without restarting.'); hint.set_line_wrap(True); p.pack_start(hint,False,False,0)
        tuning_buttons=Gtk.Box(spacing=8)
        for caption, callback in (('Preview', self.preview_tuning), ('Restore saved', self.restore_tuning)):
            button=Gtk.Button(label=caption); button.connect('clicked',callback); tuning_buttons.pack_start(button,False,False,0)
            if caption=='Preview': self.preview_button=button; button.set_sensitive(not self.prefs['auto_preview'])
        auto=Gtk.CheckButton(label='Auto-preview'); auto.set_active(self.prefs['auto_preview']); auto.set_tooltip_text('Preview changes automatically without saving. Apply settings to keep them.'); auto.connect('toggled',self.toggle_preview); tuning_buttons.pack_start(auto,False,False,0)
        p.pack_start(tuning_buttons,False,False,0)
        heading(p,'Joystick')
        for key,label in [('max_speed','Pointer speed'),('dead_zone','Dead zone'),('response_curve','Acceleration curve'),('center_x','Center X'),('center_y','Center Y'),('invert_x','Invert X'),('invert_y','Invert Y'),('enabled','Enable joystick')]: field(p,'joystick',key,label)
        heading(p,'Scroll wheel')
        for key,label in [('sensitivity','Scroll sensitivity'),('invert','Invert scroll'),('enabled','Enable scroll')]: field(p,'scroll',key,label)
        # Each profile has its own scrollable page; keep every field in
        # self.fields so Apply saves edits even on inactive profile tabs.
        p=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); p.set_border_width(12)
        book.append_page(p,Gtk.Label(label='Buttons'))
        hint=Gtk.Label(label='Enter an action such as left_click, ctrl+c, alt+tab or none.',xalign=0)
        hint.set_line_wrap(True); p.pack_start(hint,False,False,0)
        profiles_book=Gtk.Notebook(); p.pack_start(profiles_book,True,True,0)
        for section,label in (('mapping','Desktop'),('profile_creative','Creative'),('profile_media','Media'),('profile_custom','Custom')):
            panel=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); panel.set_border_width(10)
            sc=scroll_page(panel)
            profiles_book.append_page(sc,Gtk.Label(label=badge.label(label.lower())))
            for device,entries in (('Joystick',(('joystick','Press'),)),('Scroll wheel',(('scroll','Press'),)),('Dual L',(('dual_l_red','Red'),('dual_l_blue','Blue'))),('Dual R',(('dual_r_red','Red'),('dual_r_blue','Blue')))):
                if panel.get_children(): panel.pack_start(Gtk.Separator(),False,False,1)
                for i,(name,caption) in enumerate(entries): field(panel,section,name,caption,device=device if i==0 else "")
        p=page('Profiles'); heading(p,'Profile selection'); field(p,'profiles','active','Startup profile',s.PROFILE_NAMES); field(p,'profiles','switch_button','Physical switch button',('none',*NAMES)); field(p,'profiles','chord','Three-button profile chord',('none','joystick_l','joystick_r','scroll_l','scroll_r')); field(p,'profiles','chord_window_ms','Chord timing window (ms)'); field(p,'profiles','rgb_enabled','RGB indicator'); p.pack_start(Gtk.Label(label='1: Desktop (green) • 2: Creative (purple) • 3: Media (blue) • 4: Custom (gold)',xalign=0),False,False,0)
        p=page('System'); heading(p,'Hardware & diagnostics'); field(p,'general','debug','Debug logging'); field(p,'pbhub','dual_l_enabled','Enable Dual L'); field(p,'pbhub','dual_r_enabled','Enable Dual R'); field(p,'pbhub','enabled','Enable PbHub')
        heading(p,'Desktop integration')
        row=Gtk.Box(); row.pack_start(Gtk.Label(label='Show system tray icon',xalign=0),True,True,0); tray=Gtk.Switch(); tray.set_active(tray_enabled()); tray.connect('notify::active',lambda w,_:set_tray(w.get_active())); row.pack_end(tray,False,False,0); p.pack_start(row,False,False,0)
        prefs=badge.load()
        row=Gtk.Box(spacing=12); row.pack_start(Gtk.Label(label='Show temporary profile number',xalign=0),True,True,0)
        badge_switch=Gtk.Switch(); badge_switch.set_active(prefs['enabled']); row.pack_end(badge_switch,False,False,0); p.pack_start(row,False,False,0)
        row=Gtk.Box(spacing=12); row.pack_start(Gtk.Label(label='Profile number duration (seconds)',xalign=0),True,True,0)
        duration=Gtk.SpinButton.new_with_range(1,10,.5); duration.set_digits(1); duration.set_value(prefs['duration']); duration.set_sensitive(prefs['enabled']); row.pack_end(duration,False,False,0); p.pack_start(row,False,False,0)
        def update_badge(*_):
            duration.set_sensitive(badge_switch.get_active())
            try: badge.save(badge_switch.get_active(),duration.get_value())
            except (OSError,ValueError) as e: dialog(self,failure(e),True)
        badge_switch.connect('notify::active',update_badge); duration.connect('value-changed',update_badge)
        heading(p,'Service controls')
        self.status=Gtk.Label(xalign=0); p.pack_start(self.status,False,False,0)
        flow=Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE); flow.set_max_children_per_line(3); flow.set_min_children_per_line(1); flow.set_column_spacing(8); flow.set_row_spacing(8); p.pack_start(flow,False,False,0)
        for label,action in [('Start service','start'),('Stop service','stop'),('Restart service','restart')]:
            b=Gtk.Button(label=label); b.connect('clicked',lambda _,a=action:self.service(a)); flow.add(b)
        heading(p,'Automatic updates')
        for key,label in [('startup','Check at desktop startup (tray)'),('open','Check when opening Control Center')]:
            w=Gtk.CheckButton(label=label); w.set_active(self.prefs[key]); w.connect('toggled',lambda widget,k=key:self.set_pref(k,widget.get_active())); p.pack_start(w,False,False,0)
        row=Gtk.Box(spacing=8); row.pack_start(Gtk.Label(label='Periodic checks',xalign=0),True,True,0)
        interval=Gtk.ComboBoxText()
        for h in (0,6,12,24,48): interval.append(str(h),'Disabled' if not h else f'Every {h} hours')
        interval.set_active_id(str(self.prefs['hours'])); interval.connect('changed',lambda w:self.set_pref('hours',int(w.get_active_id()))); row.pack_end(interval,False,False,0); p.pack_start(row,False,False,0)
        self.update_status=Gtk.Label(xalign=0); self.update_status.set_line_wrap(True); p.pack_start(self.update_status,False,False,0)
        heading(p,'Application management'); flow=Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE); flow.set_max_children_per_line(2); p.pack_start(flow,False,False,0)
        b=Gtk.Button(label='Check for updates'); b.connect('clicked',self.check); flow.add(b); self.manual_button=b
        b=Gtk.Button(label='Roll back runtime'); b.connect('clicked',self.rollback); flow.add(b)
        b=style(Gtk.Button(label='Uninstall Pi-Deck-Input'),'deck-danger'); b.connect('clicked',self.uninstall); flow.add(b)
        p=page('About')
        for markup in ('<b>Pi-Deck-Input</b> · <a href="https://github.com/eyeofbri/Pi-Deck-Input">GitHub repository</a>',
                       'Developed by <b>eyeofbri</b> · <a href="https://github.com/eyeofbri">GitHub profile</a>',
                       'Support the project · <a href="https://buymeacoffee.com/eyeofbri">Buy me a coffee</a>'):
            label=Gtk.Label(xalign=0); label.set_markup(markup); label.set_line_wrap(True)
            p.pack_start(label,False,False,4)
        footer=style(Gtk.Box(spacing=10),'deck-footer')
        self.notice=style(Gtk.Label(label='Ready',xalign=0),'deck-muted'); self.notice.set_ellipsize(Pango.EllipsizeMode.END)
        footer.pack_start(self.notice,True,True,0)
        b=style(Gtk.Button(label='Apply settings'),'deck-primary'); b.connect('clicked',self.apply); footer.pack_end(b,False,False,0)
        outer.pack_end(footer,False,False,0)
        self.refresh(); self.show_all(); self.timer=GLib.timeout_add_seconds(2,self.refresh_profile); self.connect("destroy",self.cleanup); self.refresh_profile(); self.refresh_update(); self.update_timer=GLib.timeout_add_seconds(60,self.periodic_update); self.open_check()
    def refresh_profile(self):
        try:
            result=request("status"); self.active.set_text("Profile: "+badge.label(result["active"])+(" → "+badge.label(result["pending"]) if result["pending"] else ""))
            if self.notice.get_text()=='Settings saved live. Release held buttons to activate mappings.' and not result.get('mapping_pending'):
                self.notice.set_text('Settings saved live. Button mappings active.')
        except (OSError,ValueError): self.active.set_text("Profile: unavailable")
        return True
    def next_profile(self,_):
        try: request("next"); self.refresh_profile()
        except (OSError,ValueError) as e: dialog(self,"Live control unavailable: "+str(e),True)
    def refresh(self):
        result=subprocess.run(['/usr/bin/systemctl','is-active','pi-deck-input'],capture_output=True,text=True)
        state=result.stdout.strip() or 'unknown'
        self.status.set_text('Driver service: '+('Running' if state=='active' else state.capitalize()))
        context=self.status.get_style_context()
        context.remove_class('deck-online'); context.remove_class('deck-offline')
        context.add_class('deck-online' if state=='active' else 'deck-offline')
    def service(self,action):
        try: admin(action); self.refresh(); self.refresh_profile(); self.notice.set_text('Service command completed: '+action)
        except Exception as e: dialog(self,failure(e),True)
    def preview_tuning(self,_):
        try:
            values={key:getter() for section,key,getter,_ in self.fields
                    if section in ('joystick','scroll') and key in TUNING}
            request_tune(values)
            self.notice.set_text('Temporary tuning active. Apply to save, or restore saved tuning.')
        except Exception as e: dialog(self,failure(e),True)
    def restore_tuning(self,_):
        self.cancel_preview()
        try:
            saved=tuning(effective())
            request_tune(saved)
            self.restoring_tuning=True
            try:
                self.fields=restore_tuning_fields(self.fields,self.tuning_setters,saved)
            finally: self.restoring_tuning=False
            self.notice.set_text('Saved tuning restored.')
        except Exception as e: dialog(self,failure(e),True)
    def apply(self,_):
        self.cancel_preview()
        try:
            data=read()
            for section,key,getter,original in self.fields:
                if getter()!=original: data.setdefault(section,{})[key]=getter()
            result=save(data)
            # Refresh baseline only after a successful save, so subsequent edits
            # (including returning to the original value) are persisted.
            self.fields = [(section,key,getter,getter()) for section,key,getter,_ in self.fields]
            self.refresh(); self.refresh_profile()
            self.notice.set_text('Settings saved live. Release held buttons to activate mappings.' if result=='live-mapping' else 'Settings saved live.' if result=='live' else 'Settings saved. Driver restarted.')
        except Exception as e: dialog(self,failure(e),True)
    def cleanup(self,*_):
        self.closed=True
        for source in (self.timer,self.update_timer,self.preview_timer):
            if source: GLib.source_remove(source)
    def set_pref(self,key,value):
        try:
            self.prefs=updater.preferences(); self.prefs[key]=value; updater.save_preferences(self.prefs)
        except OSError as e: self.notice.set_text(str(e))
    def toggle_preview(self,w):
        self.set_pref('auto_preview',w.get_active())
        self.preview_button.set_sensitive(not w.get_active())
        if not w.get_active(): self.cancel_preview()
        else: self.schedule_preview()
    def cancel_preview(self):
        if self.preview_timer: GLib.source_remove(self.preview_timer); self.preview_timer=None
    def schedule_preview(self,*_):
        if self.restoring_tuning or not self.prefs['auto_preview']: return
        self.cancel_preview(); self.preview_timer=GLib.timeout_add(250,self.auto_preview)
    def auto_preview(self):
        self.preview_timer=None
        try:
            request_tune({key:getter() for section,key,getter,_ in self.fields if section in ('joystick','scroll') and key in TUNING})
            self.notice.set_text('Temporary tuning active. Apply to save.')
        except Exception as e: self.notice.set_text('Preview unavailable: '+str(e))
        return False
    def open_check(self):
        if updater.preferences()['open']: self.start_check('open')
    def periodic_update(self):
        self.refresh_update()
        hours=updater.preferences()['hours']; state=updater.cached()
        if hours and time.time()-state.get('success',0)>=hours*3600 and time.time()>=state.get('retry',0): self.start_check('periodic')
        return True
    def refresh_update(self):
        state=updater.cached(); found=updater.candidate(state,VERSION)
        self.update_button.set_visible(bool(found))
        if found: self.update_button.set_label(('Update to ' if found[1] else 'Release ')+found[0])
        success=state.get('success'); retry=state.get('retry',0)
        status='Last check: '+(time.strftime('%Y-%m-%d %H:%M',time.localtime(success)) if success else 'Never')
        if state.get('error'): status+='\n'+state['error']
        if retry>time.time(): status+=' — retry after '+time.strftime('%H:%M',time.localtime(retry))
        self.update_status.set_text(status); self.manual_button.set_sensitive(not self.checking and retry<=time.time() and time.time()-state.get('attempt',0)>=60)
    def check(self,b): self.start_check('manual')
    def start_check(self,reason):
        if self.checking or self.closed: return
        self.checking=True; self.manual_button.set_sensitive(False)
        def work():
            try: state=updater.discover(reason)
            except Exception as e: state={'error':str(e)}
            def done():
                if self.closed: return False
                self.checking=False; self.refresh_update()
                if reason=='manual':
                    if state.get('error'): dialog(self,state['error'],True)
                    elif updater.candidate(state,VERSION): self.offer_update(None)
                    else: dialog(self,'No newer release found.')
                return False
            GLib.idle_add(done)
        threading.Thread(target=work,daemon=True).start()
    def offer_update(self,_):
        found=updater.candidate(updater.cached(),VERSION)
        if not found: return
        tag,ready=found
        if updater.cached().get('retry',0)>time.time():
            dialog(self,'Update checks are temporarily paused. See the System tab for retry status.'); return
        if not ready:
            if confirm(self,tag+' has no verified runtime asset yet. Open release page?'): Gio.AppInfo.launch_default_for_uri('https://github.com/eyeofbri/Pi-Deck-Input/releases/tag/'+tag,None)
        elif confirm(self,tag+' is available. Download and install? Administrator authentication is required. Save pending edits first.'):
            self.update_runtime('update',tag)
    def rollback(self,_):
        if confirm(self,'Restore the previous runtime? Personal settings are retained. Administrator authentication is required.'):
            self.update_runtime('rollback')
    def update_runtime(self,action,tag=None):
        self.set_sensitive(False)
        def work():
            try: admin(action,tag)
            except Exception as e:
                msg=failure(e); GLib.idle_add(lambda:(self.set_sensitive(True),dialog(self,msg,True),self.refresh(),False)[-1]); return
            def done():
                self.set_sensitive(True)
                dialog(self,'Runtime changed successfully. Close and reopen Control Center and log out/in or reboot to reload the tray.'); self.close(); return False
            GLib.idle_add(done)
        threading.Thread(target=work,daemon=True).start()
    def uninstall(self,_):
        if confirm(self,'Remove installed driver and graphical tools? Personal settings are retained.'):
            try: admin('uninstall'); set_tray(False); self.close()
            except Exception as e: dialog(self,failure(e),True)

class App(Gtk.Application):
    def __init__(self): super().__init__(application_id='com.eyeofbri.PiDeckInput')
    def do_activate(self):
        w=self.get_active_window()
        if w: w.present(); w.open_check()
        else:
            try: Window(self)
            except Exception as e: dialog(None,failure(e),True)

def tray():
    import fcntl
    lock= open(Path(os.environ.get('XDG_RUNTIME_DIR',f'/run/user/{os.getuid()}'))/'pi-deck-tray.lock','w')
    try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError: return
    if not tray_enabled(): return
    gi.require_version('AyatanaAppIndicator3','0.1')
    from gi.repository import AyatanaAppIndicator3 as Indicator
    ind=Indicator.Indicator.new('pi-deck-input','pi-deck-input',Indicator.IndicatorCategory.APPLICATION_STATUS)
    menu=Gtk.Menu()
    def cycle(_):
        try:
            request('next')
        except Exception as e: dialog(None,failure(e),True)
    for label,callback in [('Next profile',cycle),('Open Control Center',lambda _:subprocess.Popen([sys.executable,str(ROOT/'gui/app.py')]))]:
        item=Gtk.MenuItem(label=label); item.connect('activate',callback); menu.append(item)
    next_item=menu.get_children()[0]
    menu.show_all(); ind.set_menu(menu); ind.set_status(Indicator.IndicatorStatus.ACTIVE)
    state=badge.Badge(); current='pi-deck-input'
    def check():
        nonlocal current
        if not tray_enabled() or not (ROOT/'gui/app.py').exists(): Gtk.main_quit(); return False
        try: active=request('status')['active']
        except (OSError,ValueError,KeyError): active=None
        if active in s.PROFILE_NAMES:
            upcoming=s.PROFILE_NAMES[(s.PROFILE_NAMES.index(active)+1)%len(s.PROFILE_NAMES)]
            next_item.set_label('Next profile: '+badge.label(upcoming))
        else: next_item.set_label('Next profile')
        icon=state.update(active,time.monotonic(),badge.load())
        if icon != current:
            ind.set_icon_full(icon, badge.label(active) if active in s.PROFILE_NAMES else 'Pi-Deck-Input'); current=icon
        return True
    def discover_background(reason):
        def work():
            try: updater.discover(reason)
            except Exception: pass
        threading.Thread(target=work,daemon=True).start()
        return False
    def periodic():
        if updater.preferences()['hours']: discover_background('periodic')
        return True
    if updater.preferences()['startup']:
        import random
        GLib.timeout_add_seconds(random.randint(8,25),lambda:discover_background('startup'))
    GLib.timeout_add_seconds(300,periodic)
    check(); GLib.timeout_add(250,check); Gtk.main()
if __name__=='__main__':
    if '--tray-on' in sys.argv: set_tray(True)
    elif '--tray-off' in sys.argv: set_tray(False)
    elif '--tray' in sys.argv: tray()
    else:
        Gdk.set_program_class('pi-deck-input')
        Gtk.Window.set_default_icon_name('pi-deck-input')
        App().run([sys.argv[0]])
