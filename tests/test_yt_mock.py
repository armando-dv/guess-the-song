import os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
MOCK = """
window.__yt = {created:0, cues:[], destroyed:0, pauses:0};
window.YT = {Player: function(id, opts){
  window.__yt.created++;
  var self=this; var el=document.getElementById(id);
  var f=document.createElement('iframe'); f.id='fakeframe'; el.replaceWith(f);
  this.cueVideoById=function(v){window.__yt.cues.push(v)};
  this.pauseVideo=function(){window.__yt.pauses++}; this.mute=function(){}; this.unMute=function(){}; this.seekTo=function(){}; this.loadVideoById=function(v){window.__yt.loads=(window.__yt.loads||[]).concat(v)}; this.playVideo=function(){opts.events.onStateChange({data:1})};
  this.getPlayerState=function(){return -1}; this.destroy=function(){window.__yt.destroyed++; f.remove()};
  window.__yt.first=opts.videoId;
  setTimeout(function(){opts.events.onReady({})},50);
}};
setTimeout(function(){window.onYouTubeIframeAPIReady && window.onYouTubeIframeAPIReady()},10);
"""
with sync_playwright() as p:
    b=p.chromium.launch(); ctx=b.new_context(viewport={'width':393,'height':851},is_mobile=True)
    page=ctx.new_page(); errs=[]
    page.on('pageerror', lambda e: errs.append(str(e)))
    page.route('**/iframe_api', lambda r: r.fulfill(content_type='application/javascript', body=MOCK))
    page.goto('file://' + ROOT + '/index.html?lang=es')
    page.click('[data-a=new]'); page.click('[data-a=addp]'); page.click('[data-a=addp]'); page.click('[data-a=laps][data-v="1"]')
    page.click('[data-a=start]'); page.click('[data-a=go]'); page.wait_for_timeout(300)
    print('after start', page.evaluate('window.__yt'))
    page.click('[data-a=confirm]'); page.wait_for_timeout(100)
    print('board', page.evaluate('window.__yt'), page.is_visible('#roundApp'))
    page.click('[data-a=next]'); page.click('[data-a=go]'); page.wait_for_timeout(100)
    print('round2', page.evaluate('window.__yt'), page.is_visible('#fakeframe'), 'Ronda 2' in page.inner_text('#roundApp'))
    page.click('[data-a=skip]'); page.click('[data-a=broken]')
    print('after skips', page.evaluate('window.__yt'))
    for r in range(2,6):
        page.click('[data-a=confirm]')
        if r<5: page.click('[data-a=next]'); page.click('[data-a=go]')
    print('end', page.evaluate('window.__yt'), 'fin de la partida' in page.inner_text('#app').lower())
    a=page.evaluate('window.__yt'); assert a['created']==1, a
    print('errors', errs); assert not errs
