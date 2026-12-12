#!/usr/bin/env python3
"""GTK3 control center, running as the desktop user."""
import sys, os, subprocess, tomllib, json, urllib.request, threading, re, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core import settings as s
from core.actions import NAMES
from core.live import request, request_tune, tuning, TUNING, calibration_result
from gui.config_io import (encode, validate, restore_tuning_fields, dirty_fields,
    factory_mapping, COMMON_ACTIONS, PROFILE_COLORS, diagnostic_summary, safe_log_events, issue_url, save_report, portable_config, import_config, reset_values, RESET_GROUPS,
    config_diff, backup_config, calibration_projection, calibration_ring_radius)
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
VERSION=(0,9,0)
# Scoped GTK3 styling: native dialogs and the desktop theme remain untouched.
STYLE = b"""
.pi-deck { background-color: #171d22; color: #e7eef2; }
.pi-deck label { color: #e7eef2; }
.pi-deck .deck-header { background-color: #222c33; border-radius: 6px; padding: 8px; }
.pi-deck .deck-footer { background-color: transparent; padding: 8px; }
.pi-deck label.deck-title { font-size: 19px; font-weight: 700; color: #55e4df; }
.pi-deck .deck-muted { color: #b0c0c9; font-size: 11px; }
.pi-deck label.deck-section { font-weight: 700; color: #55e4df; font-size: 13px; }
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
.pi-deck .deck-primary:disabled { background-color: #303b42; color: #a0afb7; opacity: 1; }
.pi-deck .mapping-tool { min-width: 26px; padding: 3px 5px; }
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

def profile_swatch(name):
    pix=GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB,True,8,12,12)
    pix.fill(int(PROFILE_COLORS[name][1:]+'ff',16))
    return pix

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
        self.values=effective(); self.calibration_setters={}; self.diagnostics_timer=None; self.diagnostics_busy=False; self.fields=[]; self.tuning_setters={}; self.restoring_tuning=False; self.prefs=updater.preferences(); self.preview_timer=None; self.checking=False; self.closed=False
        outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); outer.set_border_width(12); self.add(outer)
        head=style(Gtk.Box(spacing=12),'deck-header')
        head.pack_start(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(ICON,40,40,True)),False,False,0)
        identity=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=1)
        identity.pack_start(style(Gtk.Label(label='Pi-Deck-Input',xalign=0),'deck-title'),False,False,0)
        identity.pack_start(style(Gtk.Label(label='CONTROL CENTER  /  v'+'.'.join(map(str,VERSION)),xalign=0),'deck-muted'),False,False,0)
        head.pack_start(identity,True,True,0)
        self.active=Gtk.Label(label='Profile: —',xalign=0)
        self.active_name=Gtk.Label(label='Unavailable',xalign=0)
        active_box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=0)
        active_box.pack_start(self.active,False,False,0); active_box.pack_start(self.active_name,False,False,0)
        quick=style(Gtk.Button(label='Next profile'),'deck-quick'); quick.connect('clicked',self.next_profile)
        head.pack_end(quick,False,False,0); head.pack_end(active_box,False,False,0)
        head.pack_end(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL),False,False,0)
        self.update_button=style(Gtk.Button(),"deck-update"); self.update_button.set_no_show_all(True); self.update_button.connect("clicked",self.offer_update); head.pack_end(self.update_button,False,False,0)
        outer.pack_start(head,False,False,0)
        def heading(box,text):
            if box.get_children(): box.pack_start(Gtk.Separator(),False,False,5)
            label=style(Gtk.Label(xalign=0),'deck-section'); label.set_markup('<b>'+GLib.markup_escape_text(text)+'</b>'); box.pack_start(label,False,False,3)
        book=Gtk.Notebook(); outer.pack_start(book,True,True,0)
        def page(name):
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); box.set_border_width(12); sc=scroll_page(box); book.append_page(sc,Gtk.Label(label=name)); return box
        def field(box,section,key,label,options=None,device=None):
            runtime,default,lo,hi=s.SCHEMA[section][key]; value=self.values[runtime]
            row=Gtk.Box(spacing=8)
            if device is not None:
                title=style(Gtk.Label(xalign=0),'deck-section'); title.set_markup('<b>'+GLib.markup_escape_text(device)+'</b>'); title.set_size_request(135,-1); row.pack_start(title,False,False,0)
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
                    self.refresh_dirty()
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
                    self.refresh_dirty(); self.schedule_preview()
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
            elif section=='profiles' and key=='active':
                model=Gtk.ListStore(str,GdkPixbuf.Pixbuf,str)
                for name in s.PROFILE_NAMES:
                    model.append([name,profile_swatch(name),badge.label(name)])
                w=Gtk.ComboBox.new_with_model(model); w.set_id_column(0)
                swatch=Gtk.CellRendererPixbuf(); swatch.set_property('xpad',5)
                w.pack_start(swatch,False); w.add_attribute(swatch,'pixbuf',1)
                renderer=Gtk.CellRendererText(); w.pack_start(renderer,True); w.add_attribute(renderer,'text',2)
                w.set_active_id(value); getter=w.get_active_id
            elif options:
                w=Gtk.ComboBoxText(); [w.append(x, CHORD_LABELS[x] if key == 'chord' else badge.label(x) if section == 'profiles' and key == 'active' else x.replace('_',' ').title()) for x in options]; w.set_active_id(value); getter=w.get_active_id
            elif isinstance(default,bool):
                w=Gtk.Switch(); w.set_active(value); getter=w.get_active
            elif isinstance(default,str):
                w=Gtk.Entry(); w.set_text(value); getter=w.get_text
            else:
                w=Gtk.SpinButton.new_with_range(lo,hi,1 if isinstance(default,int) else .05); w.set_digits(0 if isinstance(default,int) else 2); w.set_value(value)
                def getter():
                    import locale
                    n=locale.atof(w.get_text())
                    if not lo<=n<=hi or (isinstance(default,int) and not n.is_integer()): raise ValueError(label+' is outside its valid range')
                    return int(n) if isinstance(default,int) else n
            if section=='joystick' and key in ('center_x','center_y','invert_x','invert_y'):
                self.calibration_setters[key]=w.set_active if key.startswith('invert') else w.set_value
            if device is not None:
                w.set_size_request(220,-1)
                entry=w
                choices=style(Gtk.MenuButton(),'mapping-tool'); choices.set_image(Gtk.Image.new_from_icon_name('pan-down-symbolic',Gtk.IconSize.BUTTON)); choices.set_tooltip_text('Choose a common action')
                menu=Gtk.Menu()
                for category, actions in COMMON_ACTIONS:
                    group=Gtk.MenuItem(label=category); submenu=Gtk.Menu(); group.set_submenu(submenu); menu.append(group)
                    for action_label, action in actions:
                        item=Gtk.MenuItem(label=action_label); item.connect('activate',lambda _,a=action,e=entry:e.set_text(a)); submenu.append(item)
                menu.show_all(); choices.set_popup(menu)
                reset=style(Gtk.Button(),'mapping-tool'); reset.set_image(Gtk.Image.new_from_icon_name('edit-undo-symbolic',Gtk.IconSize.BUTTON)); reset.set_tooltip_text('Restore factory default for this button and profile')
                def reset_mapping(_):
                    try: entry.set_text(factory_mapping(section,key,ROOT))
                    except (OSError,ValueError) as exc: dialog(self,failure(exc),True)
                reset.connect('clicked',reset_mapping)
                tools=Gtk.Box(spacing=3); tools.pack_start(choices,False,False,0); tools.pack_start(reset,False,False,0); tools.pack_start(w,False,False,0)
                row.pack_end(tools,False,False,0)
            else: row.pack_end(w,False,False,0)
            box.pack_start(row,False,False,0); self.fields.append((section,key,getter,value))
            if isinstance(w,Gtk.Switch): w.connect('notify::active',self.refresh_dirty)
            elif isinstance(w,Gtk.ComboBox): w.connect('changed',self.refresh_dirty)
            elif isinstance(w,Gtk.SpinButton):
                w.connect('value-changed',self.refresh_dirty)
                w.connect('changed',self.refresh_dirty)
            elif isinstance(w,Gtk.Entry): w.connect('changed',self.refresh_dirty)
        p=page('Pointer')
        hint=Gtk.Label(xalign=0); hint.set_markup('<span foreground="#55e4df"><b>LIVE TUNING:</b></span> Preview adjustments without restarting.'); hint.set_line_wrap(True); p.pack_start(hint,False,False,0)
        tuning_buttons=Gtk.Box(spacing=8)
        for caption, callback in (('Preview', self.preview_tuning), ('Restore saved', self.restore_tuning)):
            button=Gtk.Button(label=caption); button.connect('clicked',callback); tuning_buttons.pack_start(button,False,False,0)
            if caption=='Preview': self.preview_button=button; button.set_sensitive(not self.prefs['auto_preview'])
        auto=Gtk.CheckButton(label='Auto-preview'); auto.set_active(self.prefs['auto_preview']); auto.set_tooltip_text('Preview changes automatically without saving. Apply settings to keep them.'); auto.connect('toggled',self.toggle_preview); tuning_buttons.pack_start(auto,False,False,0)
        p.pack_start(tuning_buttons,False,False,0)
        heading(p,'Joystick')
        calibrate=Gtk.Button(label='Calibrate joystick…'); calibrate.connect('clicked',self.calibrate); p.pack_start(calibrate,False,False,0)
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
        p=page('Profiles')
        heading(p,'Profile color key')
        keyrow=Gtk.Box(spacing=8)
        for i,name in enumerate(s.PROFILE_NAMES):
            if i: keyrow.pack_start(Gtk.Label(label='|'),False,False,0)
            item=Gtk.Box(spacing=4); item.pack_start(Gtk.Image.new_from_pixbuf(profile_swatch(name)),False,False,0); item.pack_start(Gtk.Label(label=badge.label(name)),False,False,0); keyrow.pack_start(item,False,False,0)
        p.pack_start(keyrow,False,False,0)
        heading(p,'Profile Selection'); field(p,'profiles','active','Startup profile',s.PROFILE_NAMES); field(p,'profiles','switch_button','Physical switch button',('none',*NAMES)); field(p,'profiles','chord','Three-button profile chord',('none','joystick_l','joystick_r','scroll_l','scroll_r')); field(p,'profiles','chord_window_ms','Chord timing window (ms)'); field(p,'profiles','rgb_enabled','RGB indicator')
        p=page('Diagnostics'); self.diagnostics_page=book.get_n_pages()-1
        heading(p,'Hardware connectivity')
        self.diag_devices=Gtk.Label(xalign=0); self.diag_devices.set_line_wrap(True); p.pack_start(self.diag_devices,False,False,0)
        heading(p,'Physical input monitor')
        hint=Gtk.Label(label='Inputs remain active in this monitor. Use safe test actions.',xalign=0); hint.set_line_wrap(True); p.pack_start(hint,False,False,0)
        grid=Gtk.Grid(column_spacing=8,row_spacing=6); self.diag_buttons=[]
        for i,name in enumerate(('Joystick','Scroll','Dual L Red','Dual L Blue','Dual R Red','Dual R Blue')):
            w=Gtk.Label(xalign=0); w.set_text(name+': —'); w.set_hexpand(True); grid.attach(w,i%3,i//3,1,1); self.diag_buttons.append((name,w))
        p.pack_start(grid,False,False,0)
        heading(p,'Joystick & scroll activity')
        self.diag_motion=Gtk.Label(xalign=0); self.diag_motion.set_line_wrap(True); p.pack_start(self.diag_motion,False,False,0)
        b=Gtk.Button(label='Calibrate joystick…'); b.connect('clicked',self.calibrate); p.pack_start(b,False,False,0)
        heading(p,'Driver status')
        self.diag_status=Gtk.Label(xalign=0); self.diag_status.set_line_wrap(True); p.pack_start(self.diag_status,False,False,0)
        book.connect('switch-page',self.diagnostics_switch)
        p=page('System'); heading(p,'Hardware & Diagnostics'); field(p,'general','debug','Debug logging'); field(p,'pbhub','dual_l_enabled','Enable Dual L'); field(p,'pbhub','dual_r_enabled','Enable Dual R'); field(p,'pbhub','enabled','Enable PbHub')
        heading(p,'Desktop Integration')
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
        hint=style(Gtk.Label(label='Update preferences save automatically; Apply settings is for driver configuration.',xalign=0),'deck-muted'); hint.set_line_wrap(True); p.pack_start(hint,False,False,0)
        for key,label in [('startup','Check at desktop startup (tray)'),('open','Check when opening Control Center')]:
            w=Gtk.CheckButton(label=label); w.set_active(self.prefs[key]); w.connect('toggled',lambda widget,k=key:self.set_pref(k,widget.get_active())); p.pack_start(w,False,False,0)
        row=Gtk.Box(spacing=8); row.pack_start(Gtk.Label(label='Periodic checks',xalign=0),True,True,0)
        interval=Gtk.ComboBoxText()
        for h in (0,6,12,24,48): interval.append(str(h),'Disabled' if not h else f'Every {h} hours')
        interval.set_active_id(str(self.prefs['hours'])); interval.connect('changed',lambda w:self.set_pref('hours',int(w.get_active_id()))); row.pack_end(interval,False,False,0); p.pack_start(row,False,False,0)
        self.update_status=Gtk.Label(xalign=0); self.update_status.set_line_wrap(True); p.pack_start(self.update_status,False,False,0)
        heading(p,'Configuration backups')
        hint=style(Gtk.Label(label='Export saved driver settings, import a TOML backup, or reset selected settings. Desktop preferences are not included.',xalign=0),'deck-muted'); hint.set_line_wrap(True); p.pack_start(hint,False,False,0)
        flow=Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE); flow.set_max_children_per_line(2); flow.set_column_spacing(8); flow.set_row_spacing(8); p.pack_start(flow,False,False,0)
        for label,action in [('Export configuration','export'),('Import configuration','import'),('Restore backup','restore'),('Factory reset','reset')]:
            b=Gtk.Button(label=label); b.connect('clicked',lambda _,a=action:self.configuration_action(a)); flow.add(b)
        heading(p,'Application management'); flow=Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE); flow.set_max_children_per_line(2); p.pack_start(flow,False,False,0)
        b=Gtk.Button(label='Check for updates'); b.connect('clicked',self.check); flow.add(b); self.manual_button=b
        b=Gtk.Button(label='Roll back runtime'); b.connect('clicked',self.rollback); flow.add(b)
        b=style(Gtk.Button(label='Uninstall Pi-Deck-Input'),'deck-danger'); b.connect('clicked',self.uninstall); flow.add(b)
        b=Gtk.Button(label='Report Issues'); b.connect('clicked',self.report_issues); flow.add(b)
        p=page('About')
        center=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); center.set_halign(Gtk.Align.CENTER); center.set_valign(Gtk.Align.CENTER); p.pack_start(center,True,True,0)
        center.pack_start(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(ICON,72,72,True)),False,False,0)
        center.pack_start(style(Gtk.Label(label='Pi-Deck-Input'),'deck-title'),False,False,0)
        center.pack_start(Gtk.Label(label='Version '+'.'.join(map(str,VERSION))),False,False,0)
        for i,markup in enumerate(('<b>Pi-Deck-Input</b> · <a href="https://github.com/eyeofbri/Pi-Deck-Input">GitHub repository</a>',
                       'Developed by <b>eyeofbri</b> · <a href="https://github.com/eyeofbri">GitHub profile</a>',
                       'Support the project · <a href="https://buymeacoffee.com/eyeofbri">Buy me a coffee</a>')):
            label=Gtk.Label(xalign=.5); label.set_justify(Gtk.Justification.CENTER); label.set_markup(markup); label.set_line_wrap(True)
            center.pack_start(label,False,False,4)
            if i==0:
                b=Gtk.Button(label='Report Issues'); b.set_halign(Gtk.Align.CENTER); b.connect('clicked',self.report_issues); center.pack_start(b,False,False,0)
        footer=style(Gtk.Box(spacing=10),'deck-footer')
        self.notice=style(Gtk.Label(label='All settings saved',xalign=0),'deck-muted'); self.notice.set_ellipsize(Pango.EllipsizeMode.END)
        footer.pack_start(self.notice,True,True,0)
        b=style(Gtk.Button(label='Apply settings'),'deck-primary'); b.connect('clicked',self.apply); footer.pack_end(b,False,False,0); self.apply_button=b; self.refresh_dirty()
        outer.pack_end(footer,False,False,0)
        self.refresh(); self.show_all(); self.timer=GLib.timeout_add_seconds(2,self.refresh_profile); self.connect("destroy",self.cleanup); self.refresh_profile(); self.refresh_update(); self.update_timer=GLib.timeout_add_seconds(60,self.periodic_update); self.open_check()
    def diagnostics_switch(self,book,page,index):
        if self.diagnostics_timer:
            GLib.source_remove(self.diagnostics_timer); self.diagnostics_timer=None
        self.diagnostics_visible=index==self.diagnostics_page
        if self.diagnostics_visible:
            self.diagnostics_tick(); self.diagnostics_timer=GLib.timeout_add(100,self.diagnostics_tick)

    def diagnostics_tick(self):
        if self.closed or not getattr(self,'diagnostics_visible',False): return False
        if self.diagnostics_busy or getattr(self,'calibrating_gui',False): return True
        self.diagnostics_busy=True
        def work():
            try: data=request('diagnostics')
            except (OSError,ValueError): data={}
            GLib.idle_add(self.diagnostics_render,data)
        threading.Thread(target=work,daemon=True).start()
        return True

    def diagnostics_render(self,data):
        self.diagnostics_busy=False
        if self.closed or not getattr(self,'diagnostics_visible',False): return False
        snap=data.get('diagnostics',{})
        devices=snap.get('devices',{})
        self.diag_devices.set_text('\n'.join(f"{name}: {d['state'].title()}  |  I2C 0x{d['address']:02x}  |  Failed polls: {d['errors']}" for name,d in devices.items()) or 'Driver unavailable')
        for (name,w),state in zip(self.diag_buttons,snap.get('buttons',[None]*6)):
            w.set_markup(GLib.markup_escape_text(name)+': '+('<span foreground="#75dfa0"><b>Pressed</b></span>' if state is True else 'Released' if state is False else 'Unavailable'))
        xy=snap.get('xy'); scroll=snap.get('scroll_activity')
        self.diag_motion.set_text(('Raw X / Y: '+str(xy[0])+' / '+str(xy[1]) if xy else 'Joystick readings unavailable')+ ('\nScroll raw total: '+str(snap['scroll_total'])+'  |  Absolute activity: '+str(scroll) if devices.get('Scroll',{}).get('state')=='connected' else '\nScroll readings unavailable'))
        self.diag_status.set_text(f"Live control: Responding  |  Configured polling: {snap['poll_rate']} Hz\nActive profile: {data.get('active','—')}" if snap else 'Live control unavailable')
        return False

    def calibrate(self,_):
        # Lease expires in the driver if this process disappears. No config writes.
        self.cancel_preview()
        try:
            reply=request('calibrate:start')
            if reply.get('error'): raise ValueError(reply['error'])
            token=reply['lease']; snap=reply['diagnostics']
        except (OSError,ValueError,KeyError) as exc:
            dialog(self,'Calibration unavailable: '+str(exc),True); return
        self.calibrating_gui=True
        d=Gtk.Dialog(title='Joystick calibration',transient_for=self,modal=True)
        d.set_default_size(620,390); style(d,'pi-deck')
        d.add_button('Cancel',Gtk.ResponseType.CANCEL); d.add_button('Use calibration',Gtk.ResponseType.OK); d.set_response_sensitive(Gtk.ResponseType.OK,False)
        content=d.get_content_area(); content.set_spacing(8); content.set_border_width(12)
        hint=Gtk.Label(label='Gold dot shows effective direction; numbers remain raw. Circle is a dead-zone guide; filtering remains per-axis. Use touch or another mouse. Release the joystick, capture its resting center, then test directions. Joystick movement is paused; button actions remain active.',xalign=0); hint.set_line_wrap(True); content.pack_start(hint,False,False,0)
        row=Gtk.Box(spacing=12); content.pack_start(row,True,True,0)
        plot=Gtk.Image(); plot.set_size_request(235,235); row.pack_start(plot,True,True,0)
        panel=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); row.pack_start(panel,True,True,0)
        raw=Gtk.Label(xalign=0); panel.pack_start(raw,False,False,0)
        result=Gtk.Label(xalign=0); result.set_line_wrap(True); panel.pack_start(result,False,False,0)
        invert_x=Gtk.CheckButton(label='Invert X'); invert_y=Gtk.CheckButton(label='Invert Y')
        invert_x.set_active(snap['invert'][0]); invert_y.set_active(snap['invert'][1]); panel.pack_start(invert_x,False,False,0); panel.pack_start(invert_y,False,False,0)
        capture=Gtk.Button(label='Capture resting center (2 seconds)'); panel.pack_start(capture,False,False,0)
        info=Gtk.Label(label='Move joystick: right should read Right; up should read Up.',xalign=0); info.set_line_wrap(True); panel.pack_start(info,False,False,0)
        state={'snap':snap,'samples':None,'last':None,'deadline':0,'result':None,'ok':True}
        def draw(*_):
            # RGB pixbuf avoids adding a Python Cairo binding dependency.
            size=235; image=bytearray(bytes((17,23,28))*size*size)
            def point(x,y,color):
                if 0<=x<size and 0<=y<size:
                    i=(y*size+x)*3; image[i:i+3]=bytes(color)
            def line(x1,y1,x2,y2,color):
                steps=max(abs(x2-x1),abs(y2-y1),1)
                for i in range(steps+1): point(round(x1+(x2-x1)*i/steps),round(y1+(y2-y1)*i/steps),color)
            for i in (8,62,117,171,226):
                line(i,8,i,226,(45,57,65)); line(8,i,226,i,(45,57,65))
            center,dead=state['result'] or (state['snap']['center'],state['snap']['dead_zone'])
            bounds=state['snap']['range']; inv=(invert_x.get_active(),invert_y.get_active())
            def axis(v,i): return 117+round(109*calibration_projection(v,center[i],bounds,inv[i]))
            cx=cy=117
            radius=round(109*calibration_ring_radius(center,dead,bounds))
            # Draw a true circle inside the per-axis dead-zone boundary.
            # A visual guide only: the input filter is unchanged.
            if radius:
                for yy in range(-radius-1,radius+2):
                    for xx in range(-radius-1,radius+2):
                        if (radius-0.7)**2 <= xx*xx+yy*yy <= (radius+0.7)**2:
                            point(cx+xx,cy+yy,(85,228,223))
            line(cx-6,cy,cx+6,cy,(85,228,223)); line(cx,cy-6,cx,cy+6,(85,228,223))
            if state['snap'].get('xy'):
                pos=state['snap']['xy']; x,y=(axis(v,i) for i,v in enumerate(pos))
                dx,dy=((pos[i]-center[i])*(-1 if inv[i] else 1) for i in range(2))
                direction=' / '.join(v for v in ('Right' if dx>dead else 'Left' if dx<-dead else '', 'Down' if dy>dead else 'Up' if dy<-dead else '') if v) or 'Inside dead zone'
                info.set_text('Direction: '+direction)
                for dy in range(-5,6):
                    for dx in range(-5,6):
                        if dx*dx+dy*dy<=25: point(x+dx,y+dy,(234,195,77))
            pix=GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(image)),GdkPixbuf.Colorspace.RGB,False,8,size,size,size*3)
            plot.set_from_pixbuf(pix)
        invert_x.connect('toggled',draw); invert_y.connect('toggled',draw)
        draw()
        def begin(_):
            state.update(samples=[],last=None,deadline=time.monotonic()+2,result=None)
            capture.set_sensitive(False); d.set_response_sensitive(Gtk.ResponseType.OK,False); result.set_text('Keep joystick released…')
        capture.connect('clicked',begin)
        def tick():
            try:
                r=request('calibrate:renew:'+token)
                if r.get('error'): raise ValueError(r['error'])
                current=r['diagnostics']; pos=current.get('xy')
                if not pos: raise ValueError('Joystick disconnected')
                state['snap']=current; raw.set_text(f'Raw X: {pos[0]}   Y: {pos[1]}')
                draw()
                if state['samples'] is not None:
                    if current['sequence']!=state['last']:
                        state['samples'].append(pos); state['last']=current['sequence']
                    if time.monotonic()>=state['deadline']:
                        try:
                            state['result']=calibration_result(state['samples'],current['range']); c,z=state['result']
                            result.set_text(f'Measured center: {c[0]}, {c[1]}\nRecommended dead zone: {z}'); d.set_response_sensitive(Gtk.ResponseType.OK,True)
                        except ValueError as exc: result.set_text(str(exc))
                        state['samples']=None; capture.set_sensitive(True)
                return True
            except (OSError,ValueError,KeyError) as exc:
                state['ok']=False; state['timer']=None; result.set_text('Calibration stopped: '+str(exc)); capture.set_sensitive(False); d.set_response_sensitive(Gtk.ResponseType.OK,False); return False
        state['timer']=GLib.timeout_add(100,tick)
        d.show_all()
        try:
            response=d.run()
            if response==Gtk.ResponseType.OK and state['ok'] and state['result']:
                c,z=state['result']; self.restoring_tuning=True
                try:
                    for key,v in zip(('center_x','center_y','invert_x','invert_y'),(*c,invert_x.get_active(),invert_y.get_active())): self.calibration_setters[key](v)
                    self.tuning_setters['dead_zone'](z)
                finally: self.restoring_tuning=False
                self.refresh_dirty(); self.notice.set_text('Calibration staged. Apply settings to save.')
        finally:
            if state['timer']: GLib.source_remove(state['timer'])
            try: request('calibrate:end:'+token)
            except (OSError,ValueError): pass
            self.calibrating_gui=False
            d.destroy()

    def configuration_action(self,action):
        backup_dir=Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config')))/'pi-deck-input/backups'
        try:
            current=effective()
            if action=='export':
                chooser=Gtk.FileChooserDialog(title='Export saved driver configuration',transient_for=self,action=Gtk.FileChooserAction.SAVE)
                chooser.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Export',Gtk.ResponseType.OK)
                chooser.set_do_overwrite_confirmation(True); chooser.set_current_name('pi-deck-input-config-'+time.strftime('%Y-%m-%d')+'.toml')
                try:
                    if chooser.run()==Gtk.ResponseType.OK:
                        save_report(chooser.get_filename(),encode(portable_config(current)))
                        self.notice.set_text('Saved driver configuration exported.')
                finally: chooser.destroy()
                return
            if action=='reset':
                d=Gtk.Dialog(title='Factory reset',transient_for=self,modal=True)
                d.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Review reset',Gtk.ResponseType.OK)
                area=d.get_content_area(); area.set_border_width(12); area.set_spacing(8)
                hint=Gtk.Label(label='Choose settings to reset to shipped defaults. A backup is created before applying.',xalign=0); hint.set_line_wrap(True); area.pack_start(hint,False,False,0)
                checks=[]
                for group in RESET_GROUPS:
                    w=Gtk.CheckButton(label=group); w.set_active(True); area.pack_start(w,False,False,0); checks.append((group,w))
                d.show_all()
                try:
                    if d.run()!=Gtk.ResponseType.OK: return
                    groups=[group for group,w in checks if w.get_active()]
                finally: d.destroy()
                if not groups: return
                proposed=reset_values(current,ROOT,groups)
            else:
                chooser=Gtk.FileChooserDialog(title='Restore configuration backup' if action=='restore' else 'Import driver configuration',transient_for=self,action=Gtk.FileChooserAction.OPEN)
                chooser.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Review',Gtk.ResponseType.OK)
                if action=='restore' and backup_dir.is_dir(): chooser.set_current_folder(str(backup_dir))
                filt=Gtk.FileFilter(); filt.set_name('TOML configuration'); filt.add_pattern('*.toml'); chooser.add_filter(filt)
                try:
                    if chooser.run()!=Gtk.ResponseType.OK: return
                    proposed=import_config(chooser.get_filename(),ROOT)
                finally: chooser.destroy()
            diff=config_diff(current,proposed)
            if not diff:
                dialog(self,'Saved driver configuration is already identical. Unsaved edits are unchanged.'); return
            d=Gtk.Dialog(title='Review configuration changes',transient_for=self,modal=True)
            d.set_default_size(620,390); d.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Back up & apply',Gtk.ResponseType.OK)
            area=d.get_content_area(); area.set_border_width(12); area.set_spacing(8)
            hint=Gtk.Label(label='This replaces saved driver settings. Missing import keys use shipped defaults. Desktop preferences are unchanged. Unsaved edits will be discarded; the driver may restart. Keep a touchscreen or external mouse available.',xalign=0); hint.set_line_wrap(True); area.pack_start(hint,False,False,0)
            view=Gtk.TextView(); view.set_editable(False); view.set_cursor_visible(False); view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR); view.get_buffer().set_text(diff)
            sc=Gtk.ScrolledWindow(); sc.add(view); area.pack_start(sc,True,True,0); d.show_all()
            try: accepted=d.run()==Gtk.ResponseType.OK
            finally: d.destroy()
            if not accepted: return
            self.cancel_preview()
            if effective()!=current: raise ValueError('Saved configuration changed during review. Please try again.')
            path=backup_config(current,backup_dir)
            save(portable_config(proposed))
            dialog(self,'Configuration saved. Backup: '+str(path)+'\nReopen Control Center to see the restored settings.')
            self.close()
        except Exception as exc: dialog(self,failure(exc),True)

    def report_issues(self,_):
        import platform
        def bounded_command(args):
            try:
                result=subprocess.run(args,capture_output=True,text=True,timeout=3)
                return result.stdout if result.returncode==0 else ''
            except (OSError,subprocess.TimeoutExpired): return ''
        try: values=effective()
        except (OSError,ValueError): values={}
        try: live=request('diagnostics')
        except (OSError,ValueError): live={}
        status=bounded_command(['/usr/bin/systemctl','show','-p','ActiveState','--value','pi-deck-input']).strip()
        try:
            release=platform.freedesktop_os_release()
            os_name=release.get('ID','unknown')+' '+release.get('VERSION_ID','')
            if not re.fullmatch(r'[a-zA-Z0-9._ -]{1,60}',os_name): os_name='Unavailable'
        except OSError: os_name='Unavailable'
        try:
            model=Path('/proc/device-tree/model').read_bytes().decode(errors='replace').strip('\x00\n')
            if not re.fullmatch(r'Raspberry Pi [A-Za-z0-9 .+()-]{1,80}',model): model='Unavailable'
        except OSError: model='Unavailable'
        desktop=os.environ.get('XDG_CURRENT_DESKTOP','').lower().split(':')
        known=('labwc','wayfire','lxde','xfce','gnome','kde','mate','cinnamon')
        screen=self.get_screen(); display=screen.get_display(); monitor=display.get_monitor_at_window(self.get_window()); geometry=monitor.get_geometry() if monitor else None
        system={'OS':os_name,'Architecture':platform.machine() if platform.machine() in ('aarch64','armv7l','armv6l','x86_64','i686') else 'Unavailable',
                'Python':platform.python_version(),'GTK':f'{Gtk.get_major_version()}.{Gtk.get_minor_version()}.{Gtk.get_micro_version()}',
                'Desktop':next((x for x in known if x in desktop),'Unavailable'),
                'Session':os.environ.get('XDG_SESSION_TYPE') if os.environ.get('XDG_SESSION_TYPE') in ('wayland','x11') else 'Unavailable',
                'Hardware':model,'Display':f'{geometry.width}x{geometry.height} (logical)' if geometry else 'Unavailable'}
        d=Gtk.Dialog(title='Report Issues',transient_for=self,modal=True); d.set_default_size(680,420)
        d.add_button('Close',Gtk.ResponseType.CLOSE); d.add_button('Copy report',101); d.add_button('Save report',102); d.add_button('Open GitHub',103)
        content=d.get_content_area(); content.set_spacing(8); content.set_border_width(12)
        hint=Gtk.Label(label='Review the report before sharing. GitHub issues are public. Nothing is submitted automatically.',xalign=0); hint.set_line_wrap(True); content.pack_start(hint,False,False,0)
        checks=[]
        for label,enabled in (('System and application information',True),('Driver and hardware status',True),('Saved input configuration (optional)',False),('Recent connection events (optional; filtered)',False)):
            w=Gtk.CheckButton(label=label); w.set_active(enabled); checks.append(w); content.pack_start(w,False,False,0)
        preview=Gtk.TextView(); preview.set_editable(False); preview.set_cursor_visible(False); preview.set_monospace(True); preview.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        sc=Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC); sc.set_min_content_height(110); sc.add(preview); content.pack_start(sc,True,True,0)
        logs=[None]; current=['','']
        def rebuild(*_):
            summary=diagnostic_summary('v'+'.'.join(map(str,VERSION)),values,status,live,system,checks[0].get_active(),checks[1].get_active())
            report=summary
            if checks[2].get_active():
                # Only the validated settings schema, not arbitrary file contents.
                config={section:{key:values[spec[0]] for key,spec in entries.items() if spec[0] in values} for section,entries in s.SCHEMA.items()}
                report+='\n\n## Saved input configuration\n'+(encode(config) if values else 'Unavailable')
            if checks[3].get_active():
                if logs[0] is None:
                    logs[0]=safe_log_events(bounded_command(['/usr/bin/journalctl','-u','pi-deck-input','-n','100','--no-pager','-o','cat']))
                report+='\n\n## Recent connection events\n'+(logs[0] or 'No readable matching events')
            current[:]=[summary,report]; preview.get_buffer().set_text(report)
        for w in checks: w.connect('toggled',rebuild)
        rebuild(); d.show_all()
        try:
            while True:
                response=d.run()
                if response==101:
                    clipboard=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); clipboard.set_text(current[1],-1); clipboard.store()
                elif response==102:
                    chooser=Gtk.FileChooserDialog(title='Save diagnostic report',transient_for=d,action=Gtk.FileChooserAction.SAVE)
                    chooser.add_buttons('Cancel',Gtk.ResponseType.CANCEL,'Save',Gtk.ResponseType.OK); chooser.set_do_overwrite_confirmation(True); chooser.set_current_name('pi-deck-input-diagnostics-'+time.strftime('%Y-%m-%d')+'.txt')
                    try:
                        if chooser.run()==Gtk.ResponseType.OK: save_report(chooser.get_filename(),current[1])
                    except OSError as exc: dialog(d,failure(exc),True)
                    finally: chooser.destroy()
                elif response==103:
                    try: Gio.AppInfo.launch_default_for_uri(issue_url(current[0]),None)
                    except GLib.Error as exc: dialog(d,str(exc),True)
                else: break
        finally: d.destroy()

    def refresh_dirty(self,*_):
        if not hasattr(self,'apply_button') or self.restoring_tuning: return
        dirty=dirty_fields(self.fields)
        self.apply_button.set_sensitive(dirty)
        if dirty and self.notice.get_text() in ('Ready','All settings saved','Unsaved changes'): self.notice.set_text('Unsaved changes')
        elif not dirty and self.notice.get_text()=='Unsaved changes': self.notice.set_text('All settings saved')

    def refresh_profile(self):
        try:
            result=request("status"); name=result['active']
            self.active.set_text(f'Profile {s.PROFILE_NAMES.index(name)+1}:')
            self.active_name.set_markup(f'<span foreground="{PROFILE_COLORS[name]}"><b>{name.title()}</b></span>')
            pending=result.get('pending'); self.active_name.set_tooltip_text('Pending: '+badge.label(pending) if pending in s.PROFILE_NAMES else None)
            if self.notice.get_text()=='Settings saved live. Release held buttons to activate mappings.' and not result.get('mapping_pending'):
                self.notice.set_text('Settings saved live. Button mappings active.')
        except (OSError,ValueError,KeyError): self.active.set_text("Profile: —"); self.active_name.set_text("Unavailable"); self.active_name.set_tooltip_text(None)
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
            self.refresh_dirty(); self.notice.set_text('Saved tuning restored.')
        except Exception as e: dialog(self,failure(e),True)
    def apply(self,_):
        self.cancel_preview()
        if not dirty_fields(self.fields): return
        self.apply_button.set_sensitive(False)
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
        finally: self.refresh_dirty()
    def cleanup(self,*_):
        self.closed=True
        for source in (self.timer,self.update_timer,self.preview_timer,self.diagnostics_timer):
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
