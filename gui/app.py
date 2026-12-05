#!/usr/bin/env python3
"""GTK3 control center, running as the desktop user."""
import sys, os, subprocess, tomllib, json, urllib.request, threading, re, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core import settings as s
from core.actions import NAMES
from core.live import request
from gui.config_io import encode, validate
from gui import profile_badge as badge
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GLib, Gio, GdkPixbuf
CFG=Path('/etc/pi-deck-input/config.local.toml')
AUTO=Path(os.environ.get('XDG_CONFIG_HOME',str(Path.home()/'.config')))/'autostart/pi-deck-input-tray.desktop'
ICON=str(ROOT/'assets/pi-deck-input.png')
VERSION=(0,7,5)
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
    text=encode(data); validate(text,ROOT); admin('save',text)

def failure(exc): return getattr(exc,'stderr',None) or str(exc)

class Window(Gtk.ApplicationWindow):
    def __init__(self,app):
        super().__init__(application=app,title='Pi-Deck-Input • Control Center'); self.set_default_size(850,480); self.set_icon_from_file(ICON)
        self.values=effective(); self.fields=[]
        outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); outer.set_border_width(12); self.add(outer)
        head=Gtk.Box(spacing=12); head.pack_start(Gtk.Image.new_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(ICON,48,48,True)),False,False,0); title=Gtk.Label(xalign=0); title.set_markup('<span size="large" weight="bold">Pi-Deck-Input</span>  <span weight="normal" size="small">v0.7.5</span>'); head.pack_start(title,False,False,0)
        self.active=Gtk.Label(label='Profile: —'); head.pack_end(self.active,False,False,0)
        quick=Gtk.Button(label='Next profile'); quick.connect('clicked',self.next_profile); head.pack_end(quick,False,False,0); outer.pack_start(head,False,False,0)
        def heading(box,text):
            if box.get_children(): box.pack_start(Gtk.Separator(),False,False,5)
            label=Gtk.Label(xalign=0); label.set_markup('<b>'+text+'</b>'); box.pack_start(label,False,False,3)
        book=Gtk.Notebook(); outer.pack_start(book,True,True,0)
        def page(name):
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8); box.set_border_width(12); sc=Gtk.ScrolledWindow(); sc.add(box); book.append_page(sc,Gtk.Label(label=name)); return box
        def field(box,section,key,label,options=None):
            runtime,default,lo,hi=s.SCHEMA[section][key]; value=self.values[runtime]
            row=Gtk.Box(spacing=12); row.pack_start(Gtk.Label(label=label,xalign=0),True,True,0)
            if options:
                w=Gtk.ComboBoxText(); [w.append(x, CHORD_LABELS[x] if key == 'chord' else badge.label(x) if section == 'profiles' and key == 'active' else x.replace('_',' ').title()) for x in options]; w.set_active_id(value); getter=w.get_active_id
            elif isinstance(default,bool):
                w=Gtk.Switch(); w.set_active(value); getter=w.get_active
            elif isinstance(default,str):
                w=Gtk.Entry(); w.set_text(value); getter=w.get_text
            else:
                w=Gtk.SpinButton.new_with_range(lo,hi,1 if isinstance(default,int) else .05); w.set_digits(0 if isinstance(default,int) else 2); w.set_value(value); getter=w.get_value_as_int if isinstance(default,int) else w.get_value
            row.pack_end(w,False,False,0); box.pack_start(row,False,False,0); self.fields.append((section,key,getter,value))
        p=page('Pointer'); heading(p,'Joystick')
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
            sc=Gtk.ScrolledWindow(); sc.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC); sc.add(panel)
            profiles_book.append_page(sc,Gtk.Label(label=badge.label(label.lower())))
            for device,entries in (('Joystick',(('joystick','Press'),)),('Scroll wheel',(('scroll','Press'),)),('Dual L',(('dual_l_red','Red'),('dual_l_blue','Blue'))),('Dual R',(('dual_r_red','Red'),('dual_r_blue','Blue')))):
                heading(panel,device)
                for name,caption in entries: field(panel,section,name,caption)
        p=page('Profiles'); field(p,'profiles','active','Startup profile',s.PROFILE_NAMES); field(p,'profiles','switch_button','Physical switch button',('none',*NAMES)); field(p,'profiles','chord','Three-button profile chord',('none','joystick_l','joystick_r','scroll_l','scroll_r')); field(p,'profiles','chord_window_ms','Chord timing window (ms)'); field(p,'profiles','rgb_enabled','RGB indicator'); p.pack_start(Gtk.Label(label='1: Desktop (green) • 2: Creative (purple) • 3: Media (blue) • 4: Custom (gold)',xalign=0),False,False,0)
        p=page('System'); field(p,'general','debug','Debug logging'); field(p,'pbhub','dual_l_enabled','Enable Dual L'); field(p,'pbhub','dual_r_enabled','Enable Dual R'); field(p,'pbhub','enabled','Enable PbHub')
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
        self.status=Gtk.Label(xalign=0); p.pack_start(self.status,False,False,0)
        heading(p,'Service controls'); flow=Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE); flow.set_max_children_per_line(3); flow.set_min_children_per_line(1); flow.set_column_spacing(8); flow.set_row_spacing(8); p.pack_start(flow,False,False,0)
        for label,action in [('Start service','start'),('Stop service','stop'),('Restart service','restart')]:
            b=Gtk.Button(label=label); b.connect('clicked',lambda _,a=action:self.service(a)); flow.add(b)
        heading(p,'Application management'); flow=Gtk.FlowBox(); flow.set_selection_mode(Gtk.SelectionMode.NONE); flow.set_max_children_per_line(2); p.pack_start(flow,False,False,0)
        b=Gtk.Button(label='Check for updates'); b.connect('clicked',self.check); flow.add(b)
        b=Gtk.Button(label='Roll back runtime'); b.connect('clicked',self.rollback); flow.add(b)
        b=Gtk.Button(label='Uninstall Pi-Deck-Input'); b.connect('clicked',self.uninstall); flow.add(b)
        p=page('About')
        for markup in ('<b>Pi-Deck-Input</b> · <a href="https://github.com/eyeofbri/Pi-Deck-Input">GitHub repository</a>',
                       'Developed by <b>eyeofbri</b> · <a href="https://github.com/eyeofbri">GitHub profile</a>',
                       'Support the project · <a href="https://buymeacoffee.com/eyeofbri">Buy me a coffee</a>'):
            label=Gtk.Label(xalign=0); label.set_markup(markup); label.set_line_wrap(True)
            p.pack_start(label,False,False,4)
        b=Gtk.Button(label='Apply settings & restart service'); b.connect('clicked',self.apply); outer.pack_end(b,False,False,0)
        self.refresh(); self.show_all(); self.timer=GLib.timeout_add_seconds(2,self.refresh_profile); self.connect("destroy",lambda *_:GLib.source_remove(self.timer)); self.refresh_profile()
    def refresh_profile(self):
        try:
            result=request("status"); self.active.set_text("Profile: "+badge.label(result["active"])+(" → "+badge.label(result["pending"]) if result["pending"] else ""))
        except (OSError,ValueError): self.active.set_text("Profile: unavailable")
        return True
    def next_profile(self,_):
        try: request("next"); self.refresh_profile()
        except (OSError,ValueError) as e: dialog(self,"Live control unavailable: "+str(e),True)
    def refresh(self):
        result=subprocess.run(['/usr/bin/systemctl','is-active','pi-deck-input'],capture_output=True,text=True); self.status.set_text('Driver service: '+result.stdout.strip())
    def service(self,action):
        try: admin(action); self.refresh()
        except Exception as e: dialog(self,failure(e),True)
    def apply(self,_):
        try:
            data=read()
            for section,key,getter,original in self.fields:
                if getter()!=original: data.setdefault(section,{})[key]=getter()
            save(data)
            # Refresh baseline only after a successful save, so subsequent edits
            # (including returning to the original value) are persisted.
            self.fields = [(section,key,getter,getter()) for section,key,getter,_ in self.fields]
            self.refresh(); self.refresh_profile()
            dialog(self,'Settings saved. Driver restarted.')
        except Exception as e: dialog(self,failure(e),True)
    def check(self,b):
        b.set_sensitive(False)
        def work():
            try:
                from gui import updater
                releases=json.loads(updater.fetch(updater.REPO+'/releases',1024*1024))
                tags=[(updater.version(x['tag_name']),x) for x in releases if not x.get('draft') and re.fullmatch(r'v\d{1,4}\.\d{1,4}\.\d{1,4}',x.get('tag_name',''))]
                latest=max(tags,key=lambda x:x[0],default=(VERSION,None))
                def done():
                    b.set_sensitive(True)
                    if latest[0]<=VERSION: dialog(self,'No newer release found.'); return False
                    obj=latest[1]; tag=obj['tag_name']
                    try: updater.asset(obj)
                    except ValueError:
                        if confirm(self,tag+' requires manual installation. Open release page?'): Gio.AppInfo.launch_default_for_uri('https://github.com/eyeofbri/Pi-Deck-Input/releases/tag/'+tag,None)
                    else:
                        if confirm(self,tag+' is available. Download and install the official runtime package? Administrator authentication is required. Save any pending edits first.'): self.update_runtime('update',tag)
                    return False
                GLib.idle_add(done)
            except Exception as e:
                msg=str(e); GLib.idle_add(lambda:(b.set_sensitive(True),dialog(self,msg,True),False)[-1])
        threading.Thread(target=work,daemon=True).start()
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
        if w: w.present()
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
    check(); GLib.timeout_add(250,check); Gtk.main()
if __name__=='__main__':
    if '--tray-on' in sys.argv: set_tray(True)
    elif '--tray-off' in sys.argv: set_tray(False)
    elif '--tray' in sys.argv: tray()
    else: App().run([sys.argv[0]])
