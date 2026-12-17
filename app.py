"""Run: python app.py (local Bokeh server; no BI tools or external API needed)."""
import argparse
from pathlib import Path
from bokeh.server.server import Server
from bokeh.models import InlineStyleSheet
from dashboard import build_document
from data_model import load_data,ROOT

CSS = """
:host { width:100%; font-family: system-ui, Segoe UI, sans-serif; color:#172D41; }
.header, .status, .kpis, .note {width:100%;box-sizing:border-box;}
.header {background:#153348;color:white;padding:25px 28px;border-radius:12px;margin:6px 0 12px;}
.header h1 {font-size:30px;line-height:1.15;margin:7px 0;font-weight:720;}.header p {font-size:14px;color:#dae6ef;margin:8px 0;}.eyebrow {color:#b4dce4;font-size:12px;letter-spacing:2px;font-weight:700;}.story {font-size:13px;border-top:1px solid #456274;padding-top:12px;margin-top:15px;}
.section {padding:8px 3px 0}.section h2 {font-size:21px;color:#16354c;margin:12px 0 4px;}.section p {color:#53677A;font-size:13px;margin:0 0 6px;}.note {font-size:12px;line-height:1.6;padding:7px 10px;color:#455d70;background:#f2f6fa;border-radius:6px;}.status {background:#e5f1f8;padding:10px 12px;border-left:4px solid #2166ac;font-size:13px;line-height:1.5;}.error {background:#fff3e5;padding:12px;color:#733b00;}.kpis {display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:10px;margin:8px 0;}.kpis div {border:1px solid #dce5ed;border-radius:9px;padding:13px 15px;background:white;}.kpis small,.kpis span {display:block;color:#53677a;font-size:12px;}.kpis strong {display:block;font-size:25px;color:#17384f;margin:6px 0; font-variant-numeric:tabular-nums;}
"""

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--port',type=int,default=8050);ap.add_argument('--no-browser',action='store_true');args=ap.parse_args()
    data=load_data()
    def modify(doc):
        build_document(doc,*data)
        # Bokeh shadow DOM: attach stylesheet to each Div containing HTML.
        from bokeh.models import Div
        for m in doc.select({'type':Div}):m.stylesheets=[InlineStyleSheet(css=CSS)];m.styles={'width':'100%'}
    server=Server({'/':modify},port=args.port,address='127.0.0.1');server.start()
    url=f'http://127.0.0.1:{args.port}/';print(f'EnerScope running at {url}',flush=True)
    if not args.no_browser:server.io_loop.add_callback(server.show,'/')
    try:server.io_loop.start()
    except KeyboardInterrupt:print('EnerScope stopped.')

if __name__=='__main__':main()
