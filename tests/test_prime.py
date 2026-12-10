import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
MOCK = """
window.__c = [];
window.YT = {Player: function(id, opts){
  var self=this, st=-1, f=document.createElement('iframe'); document.getElementById(id).replaceWith(f);
  function emit(s,d){ setTimeout(function(){ st=s; opts.events.onStateChange({data:s}); }, d); }
  this.cueVideoById=function(v){__c.push('cue:'+v); st=5};
  this.loadVideoById=function(v){__c.push('load:'+v); emit(3,10); emit(1,60)};
  this.playVideo=function(){__c.push('play'); emit(1,10)};
  this.pauseVideo=function(){__c.push('pause'); emit(2,10)};
  this.mute=function(){__c.push('mute')}; this.unMute=function(){__c.push('unmute')}; this.seekTo=function(){__c.push('seek')};
  this.getPlayerState=function(){return st}; this.destroy=function(){f.remove()};
  setTimeout(function(){opts.events.onReady({})},window.__rd||30);
}};
setTimeout(function(){window.onYouTubeIframeAPIReady && window.onYouTubeIframeAPIReady()},5);
"""
def run(slow):
    with sync_playwright() as p:
        b=p.chromium.launch(); page=b.new_context(viewport={'width':393,'height':851}).new_page(); errs=[]
        page.on('pageerror', lambda e: errs.append(str(e)))
        if slow: page.add_init_script('window.__rd=600')
        page.route('**/iframe_api', lambda r: r.fulfill(content_type='application/javascript', body=MOCK))
        page.goto('file://' + ROOT + '/index.html?lang=es')
        page.click('[data-a=new]'); page.click('[data-a=start]')
        page.wait_for_timeout(400)
        loads=lambda: len([c for c in page.evaluate('__c') if c.startswith('load')])
        assert loads()==0, 'no se precarga con el traspaso a la vista'
        page.click('[data-a=go]')
        btn=page.locator('[data-a=toggle]')
        assert btn.is_disabled() and 'Cargando' in btn.inner_text(), 'el botón debe estar desactivado mientras carga'
        page.wait_for_timeout(300 if slow else 20)
        assert btn.is_disabled()
        page.wait_for_timeout(1000)
        calls=page.evaluate('__c'); print('slow' if slow else 'normal', calls)
        i=lambda x: next(k for k,v in enumerate(calls) if v.startswith(x))
        assert calls.count('mute')==1 and i('mute')<i('load')<i('pause')<i('seek')<i('unmute'), calls
        assert btn.is_enabled() and 'Reproducir' in btn.inner_text()
        assert page.locator('#timer .t-idle').count()==1, 'tras precargar no corre el tiempo'
        btn.click(); page.wait_for_timeout(150)
        assert page.evaluate('__c')[-1]=='play' and 'Pausar' in page.inner_text('#controls')
        assert page.locator('#timer .t-idle').count()==0
        n=loads()
        page.click('[data-a=confirm]'); page.wait_for_timeout(300); assert loads()==n, 'con el marcador a la vista no debe precargarse'
        page.click('[data-a=next]'); page.wait_for_timeout(300); assert loads()==n, 'tampoco en el traspaso'
        page.click('[data-a=go]')
        assert btn.is_disabled(); page.wait_for_timeout(500)
        assert loads()==n+1 and btn.is_enabled()
        # cambiar de canción también desactiva el botón hasta que cargue
        page.click('[data-a=skip]'); assert btn.is_disabled(); page.wait_for_timeout(500); assert btn.is_enabled()
        print('errors',errs); assert not errs
run(False); run(True); print('PRIME OK')
