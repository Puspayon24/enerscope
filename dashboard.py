"""Python/Bokeh visual analytics application. All data operations and interactions are Python."""
import json
from datetime import date
import numpy as np
import pandas as pd
from bokeh.layouts import column, row
from bokeh.models import (ColumnDataSource, Div, Select, DatePicker, MultiChoice, Spinner,
    Button, HoverTool, TapTool, BoxSelectTool, LinearColorMapper, ColorBar, FactorRange,
    Range1d, DataRange1d, Span, LabelSet, NumeralTickFormatter, DatetimeTickFormatter, Legend, LegendItem)
from bokeh.palettes import Blues9, RdBu11, Viridis256
from bokeh.plotting import figure
from bokeh.transform import transform
from data_model import *
from temporal_views import TemporalViews
from advanced_views import AdvancedViews

INK='#172D41'; MUTED='#53677A'; BG='#F1F5F9'; GRID='#E5EBF1'; GRAY='#ABB8C4'
SEQ=list(reversed(Blues9))
DIV=['#8c2d04','#b45309','#d97706','#f9c68c','#fee9d1','#f7f7f7','#dbeafe','#93c5fd','#60a5fa','#2563eb','#17457c']
CATEGORY_COLORS={'Low':'#DCEAF6','Moderate':'#6A9FCB','High':'#17457C','No price':'#C9D0D8'}

def src(**kwargs): return ColumnDataSource(kwargs)
def ms(t): return (pd.DatetimeIndex(t).as_unit('ms').asi8).tolist()
def numbers(x): return np.asarray(x,dtype=float).tolist()
def plot(title,height=300,**kwargs):
    p=figure(title=title,height=height,sizing_mode='stretch_width',toolbar_location='above',**kwargs)
    p.background_fill_color='white';p.border_fill_color='white';p.outline_line_color=None
    p.title.text_font_size='15px';p.title.text_color=INK;p.title.text_font_style='bold'
    p.axis.axis_label_text_color=MUTED;p.axis.major_label_text_color=MUTED;p.axis.axis_label_text_font_style='normal'
    p.grid.grid_line_color=GRID;p.toolbar.logo=None;p.min_border_left=55;p.min_border_right=18
    return p

def hover(p,renderers,tooltips): p.add_tools(HoverTool(renderers=renderers,tooltips=tooltips))
def legend(p):
    if len(p.legend):
        p.legend.location='top_left';p.legend.orientation='horizontal';p.legend.label_text_font_size='10px';p.legend.background_fill_alpha=.85

def panel(title,body): return Div(text=f'<div class="section"><h2>{title}</h2><p>{body}</p></div>',sizing_mode='stretch_width')
def note(text): return Div(text=f'<div class="note">{text}</div>',sizing_mode='stretch_width')
def card(*items): return column(*items,sizing_mode='stretch_width',css_classes=['card'],margin=(4,4,8,4))
def color_key(groups):
    """Explicit labelled swatches; separate categorical keys from numeric color bars."""
    return '<div style="font-size:11px;line-height:1.55">'+''.join(
        '<div style="margin:4px 0"><b>'+title+'</b><br>'+ ' '.join(
            f'<span style="display:inline-block;white-space:nowrap;margin:1px 5px 1px 0"><span style="display:inline-block;width:10px;height:10px;border:1px solid #53677a;border-radius:2px;background:{c};vertical-align:baseline"></span> {label}</span>' for label,c in mapping.items())+'</div>' for title,mapping in groups)+'</div>'

def fmt(v):return f'{v:,.2f}' if pd.notna(v) and np.isfinite(v) else '—'

def build_document(doc, energy=None, prices=None):
    if energy is None: energy,prices=load_data()
    e,p=energy,prices
    lo,hi=e.price_eur.quantile([.25,.75]).tolist(); spread95=float(p.abs_spread.quantile(.95))
    first,last=min(p.date),max(p.date)
    state={'focus':None,'busy':False,'updating':False,'context_key':None}
    # Controls: calendar date filters are Danish local; timelines are UTC (tooltips local).
    start=DatePicker(title='Start date (Danish time)',value=first,min_date=first,max_date=last,width=165)
    end=DatePicker(title='End date (inclusive)',value=last,min_date=first,max_date=last,width=165)
    resolution=Select(title='Time granularity',value='Daily',options=['Hourly','Daily','Weekly','Monthly'],width=140)
    season=Select(title='Season',value='All seasons',options=['All seasons']+SEASONS,width=145)
    zones=MultiChoice(title='Energy / demand zones',value=ZONE,options=ZONE,width=220)
    sources=MultiChoice(title='Show production sources',value=SOURCE,options=list(LABEL.items()),width=310)
    # MultiChoice accepts (value,label) options.
    low=Spinner(title='Low price ≤ (EUR/MWh)',value=lo,step=5,format='0.00',width=180)
    high=Spinner(title='High price > (EUR/MWh)',value=hi,step=5,format='0.00',width=180)
    threshold=Spinner(title='Minimum |spread| (EUR/MWh)',value=0,low=0,step=10,width=225)
    spread_mode=Select(title='Heatmap measure',value='Absolute',options=['Absolute','Signed'],width=155)
    map_metric=Select(title='Map metric',value='Mean price',options=['Mean price','Gross demand (sum)','Generation / demand'],width=205)
    mix_mode=Select(title='Composition heatmap mode',value='RQ2: season × price',options=['RQ2: season × price','RQ3: season × source'],width=230)
    analysis_source=Select(title='Source for heatmap / demand bars',value='total_wind',options=list(LABEL.items())+[('total','All classified sources')],width=245)
    reset=Button(label='Reset filters',button_type='default',width=105)
    clear=Button(label='Clear linked selection',button_type='primary',width=185)
    status=Div(sizing_mode='stretch_width'); kpis=Div(sizing_mode='stretch_width'); quality=Div(sizing_mode='stretch_width')
    # V0: map panels; fixed area geometry, data encoded by lightness (not geographic area).
    geom=json.loads((ROOT/'data'/'zone_geometry.json').read_text())
    xs=[[[[v[0] for v in ring] for ring in poly] for poly in geom[z]] for z in ZONE]
    ys=[[[[v[1] for v in ring] for ring in poly] for poly in geom[z]] for z in ZONE]
    mx=[9.4*.5591929035,11.9*.5591929035];my=[56.0,55.55]
    map_s=src(zone=ZONE,zone_color=[ZONE_COLORS[z] for z in ZONE],xs=xs,ys=ys,metric=[0.,0.],value=['',''],n=[0,0],x=mx,y=my,label=ZONE)
    dots=src(zone=ZONE,zone_color=[ZONE_COLORS[z] for z in ZONE],x=mx,y=my,category=['Low','Low'],mean=[0.,0.],color=['white','white'],n=[0,0],label=['DK1','DK2'],low_n=[0,0],moderate_n=[0,0],high_n=[0,0])
    mapper=LinearColorMapper(palette=DIV,low=-1,high=1,nan_color='#D1D5DB')
    mp=plot('Zone choropleth • selected observations',height=355,x_range=DataRange1d(range_padding=.08),y_range=DataRange1d(range_padding=.08),match_aspect=True,tools='pan,wheel_zoom,reset')
    mp.axis.visible=False;mp.grid.visible=False;mp.min_border_left=8;mp.min_border_right=5
    mr=mp.multi_polygons('xs','ys',source=map_s,fill_color=transform('metric',mapper),line_color='zone_color',line_width=2.2,selection_line_width=3,selection_line_color='#172D41',nonselection_fill_alpha=.65)
    mp.add_layout(ColorBar(color_mapper=mapper,title='EUR/MWh',width=10,formatter=NumeralTickFormatter(format='0,0.[00]')),'right')
    map_cb=mp.right[-1];mp.add_layout(LabelSet(x='x',y='y',text='label',source=map_s,text_font_size='12px',text_font_style='bold',text_align='center',background_fill_color='white',background_fill_alpha=.85))
    mp.add_tools(TapTool(renderers=[mr]));hover(mp,[mr],[('Zone','@zone'),('Actual metric','@value'),('Difference from two-zone mean','@metric{0,0.00}'),('Observations','@n{0,0}')])
    dm=plot('Price-category symbol map • zone mean',height=355,x_range=DataRange1d(range_padding=.08),y_range=DataRange1d(range_padding=.08),match_aspect=True,tools='pan,wheel_zoom,reset')
    dm.axis.visible=False;dm.grid.visible=False;dm.min_border_left=8;dm.min_border_right=5
    dm.multi_polygons('xs','ys',source=map_s,fill_color='#EDF2F6',line_color='#9BAAB6',line_width=1)
    dr=dm.scatter('x','y',source=dots,size=24,marker='circle',fill_color='color',line_color='zone_color',line_width=2.8)
    dm.add_layout(LabelSet(x='x',y='y',text='label',source=dots,text_font_size='11px',x_offset=12,y_offset=7,background_fill_color='white',background_fill_alpha=.9))
    dm.add_tools(TapTool(renderers=[dr]));hover(dm,[dr],[('Zone','@zone'),('Mean price','@mean{0,0.00} EUR/MWh'),('Category of mean','@category'),('Valid priced hours','@n{0,0}'),('Low hours','@low_n{0,0}'),('Moderate hours','@moderate_n{0,0}'),('High hours','@high_n{0,0}')])
    map_legend=Div(sizing_mode='stretch_width')
    # V1: price context and linked focus. One source per time bin, brush on points.
    timeline=src(x=[],start=[],end=[],label=[],n=[],price_dk1=[],price_dk2=[],focus1=[],focus2=[])
    timefig=plot('V1 · Electricity price timeline — brush horizontally to investigate',height=325,x_axis_type='datetime',x_range=Range1d(0,1),tools='pan,wheel_zoom,reset,save')
    timefig.yaxis.axis_label='Mean price (EUR/MWh)';timefig.xaxis.axis_label='Time (UTC); hover shows Danish local time'
    lines=[]; markers=[]; focuses=[]
    for i,z in enumerate(ZONE):
        c=f'price_dk{i+1}'; lr=timefig.line('x',c,source=timeline,line_color=ZONE_COLORS[z],line_width=1.9,line_dash='solid' if i==0 else 'dashed',legend_label=z);lines.append(lr)
        mrk=timefig.scatter('x',c,source=timeline,size=5,color=ZONE_COLORS[z],alpha=.35,selection_alpha=.8,nonselection_alpha=.2);markers.append(mrk)
        fr=timefig.line('x',f'focus{i+1}',source=timeline,line_color=ZONE_COLORS[z],line_width=2.8,line_dash='solid' if i==0 else 'dashed');focuses.append(fr)
        timefig.scatter('x',f'focus{i+1}',source=timeline,size=4,color=ZONE_COLORS[z],alpha=.8)
    brush=BoxSelectTool(dimensions='width',renderers=markers);timefig.add_tools(brush);timefig.toolbar.active_drag=brush;legend(timefig)
    hover(timefig,markers,[('Bin (DK local)','@label'),('DK1','@price_dk1{0.00} EUR/MWh'),('DK2','@price_dk2{0.00} EUR/MWh'),('Hourly pairs','@n{0,0}')])
    # V2: extremes, horizontal signed bars, zero anchor.
    ev=src(label=[],signed=[],absolute=[],left=[],right=[],color=[],utc=[],dk1=[],dk2=[],focus_label=[])
    extreme=plot('V2 · Top 20 absolute hourly price differences',height=450,y_range=FactorRange(factors=[]),tools='reset,save')
    extreme.xaxis.axis_label='DK1 − DK2 (EUR/MWh)';extreme.ygrid.grid_line_color=None;extreme.add_layout(Span(location=0,dimension='height',line_color=INK,line_width=1.2))
    er=extreme.hbar(y='label',left='left',right='right',height=.72,source=ev,color='color',line_color=None)
    extreme.add_tools(TapTool(renderers=[er]));hover(extreme,[er],[('Local hour','@label'),('Selection','@focus_label'),('Signed spread','@signed{0.00} EUR/MWh'),('Absolute spread','@absolute{0.00} EUR/MWh'),('DK1','@dk1{0.00}'),('DK2','@dk2{0.00}')])
    # V3: cycle heatmap. A click selects that weekday/hour across the context.
    hs=src(day=[],hour=[],value=[],n=[],focus_n=[],outline=[],alpha=[])
    hm_mapper=LinearColorMapper(palette=SEQ,low=0,high=1,nan_color='#E1E5EA')
    heat=plot('V3 · Weekday × hour price spread',height=285,x_range=[f'{h:02d}' for h in range(24)],y_range=WEEKDAYS[::-1],tools='reset,save')
    heat.grid.visible=False;heat.xaxis.axis_label='Danish local hour';heat.xaxis.major_label_text_font_size='9px'
    hr=heat.rect('hour','day',width=.96,height=.94,source=hs,fill_color=transform('value',hm_mapper),line_color='outline',line_width=1.5,fill_alpha='alpha',selection_line_color=INK,selection_line_width=2.5,nonselection_fill_alpha=.7)
    heat.add_tools(TapTool(renderers=[hr]));heat.add_layout(ColorBar(color_mapper=hm_mapper,title='EUR/MWh',width=10),'right')
    hover(heat,[hr],[('Weekday','@day'),('Hour','@hour:00'),('Mean spread','@value{0.00} EUR/MWh'),('Valid pairs (context)','@n{0,0}'),('Pairs in focus','@focus_n{0,0}')])
    # RQ1 annual/season companion: aligned bars by year; zero baseline.
    annual_s=src(x=[],v=[],n=[],color=[],year_color=[],year=[],season=[])
    annual=plot('Seasonal and annual mean absolute spread',height=270,x_range=FactorRange(factors=[]),tools='reset,save')
    annual.y_range.start=0;annual.yaxis.axis_label='EUR/MWh';annual.xaxis.major_label_orientation=.8
    ar=annual.vbar('x',top='v',width=.75,fill_color='color',line_color='year_color',line_width=2,source=annual_s);hover(annual,[ar],[('Year','@year'),('Season','@season'),('Mean absolute spread','@v{0.00}'),('Pairs','@n{0,0}')])
    extra=TemporalViews(plot,note,sorted(p.year.unique()))
    advanced=AdvancedViews(plot,note,sorted(p.year.unique()),xs,ys,mx,my)
    extra.layout.tabs=[*extra.layout.tabs,advanced.spiral_tab]
    # V4 100% stacked bars, with all-source denominator maintained even if hidden.
    mixs=src(x=[],n=[],zone=[],category=[],**{s:[] for s in SOURCE})
    mix=plot('V4 · Classified production by price category',height=320,x_range=FactorRange(factors=[]),y_range=Range1d(0,100),tools='reset,save')
    mix.yaxis.axis_label='Share of classified generation (%)'; mix.yaxis.formatter=NumeralTickFormatter(format='0')
    # Each source independently uses explicit base (selected-only stack, denominator never changes).
    mix_render=[]
    for s in SOURCE:
        r=mix.vbar('x',top=s+'_top',bottom=s+'_base',width=.76,color=COLORS[s],source=mixs,legend_label=LABEL[s]);mix_render.append(r)
        hover(mix,[r],[('Zone','@zone'),('Price category','@category'),(LABEL[s],f'@{s}{{0.00}}%'),('Valid zone-hours','@n{0,0}')])
    legend(mix)
    # V5 two equal-scale panels: selected source by season and price, or all sources by season.
    hms=[];hmfig=[];hmr=[];hmap_mapper=LinearColorMapper(palette=SEQ,low=0,high=100,nan_color='#E1E5EA')
    for z in ZONE:
        ss=src(x=[],season=[],v=[],n=[],season_color=[]);hms.append(ss)
        f=plot('V5 · '+z+' seasonal composition',height=280,x_range=FactorRange(factors=CATEGORIES),y_range=SEASONS[::-1],tools='reset,save')
        f.grid.visible=False; f.title.text_color=ZONE_COLORS[z]
        r=f.rect('x','season',width=.94,height=.94,source=ss,fill_color=transform('v',hmap_mapper),line_color='season_color',line_width=2);hmr.append(r)
        hover(f,[r],[('Season','@season'),('Category / source','@x'),('Share','@v{0.00}%'),('Zone-hours','@n{0,0}')]);f.add_layout(ColorBar(color_mapper=hmap_mapper,title='Share (%)',width=10),'right');hmfig.append(f)
    # V6 stacked step-area built with contiguous interval quads. No bridging unobserved bins.
    genfig=[];gens=[];gen_render=[];demand_render=[]; gen_notes=[]
    shared_y=Range1d(0,1);shared_x=Range1d(0,1)
    for z in ZONE:
        gs=src(x=[],left=[],right=[],label=[],n=[],consumption=[],**{s:[] for s in SOURCE});gens.append(gs)
        f=plot('V6 · '+z+' generation and demand',height=310,x_axis_type='datetime',x_range=shared_x,y_range=shared_y,tools='pan,wheel_zoom,box_zoom,reset,save')
        f.title.text_color=ZONE_COLORS[z];f.yaxis.axis_label='Energy in selected bin (MWh)';f.xaxis.axis_label='Time (UTC)';f.yaxis.formatter=NumeralTickFormatter(format='0,0')
        rr=[]
        for s in SOURCE:
            r=f.quad(left='left',right='right',bottom=s+'_base',top=s+'_top',source=gs,fill_color=COLORS[s],line_color=None,legend_label=LABEL[s]);rr.append(r)
            hover(f,[r],[('Bin (DK local)','@label'),(LABEL[s],f'@{s}{{0,0.00}} MWh'),('Demand','@consumption{0,0.00} MWh'),('Valid hours','@n')])
        # Demand step line uses independent multi-line runs to preserve gaps; markers for exact values.
        ds=src(xs=[],ys=[]);dl=f.multi_line(xs='xs',ys='ys',source=ds,color='#172D41',line_width=2.6,line_dash='dashed',legend_label='Demand')
        dmark=f.scatter('x','consumption',source=gs,size=4,color='#172D41',alpha=.7);hover(f,[dmark],[('Bin (DK local)','@label'),('Demand','@consumption{0,0.00} MWh'),('Hours','@n')])
        legend(f);genfig.append(f);gen_render.append(rr);demand_render.append(ds);gen_notes.append(note(''))
    # V7 source-specific ratio, same axes/baseline for zone comparison.
    ratios=src(x=[],v=[],n=[],zone=[],season=[],color=[],season_color=[])
    ratio=plot('V7 · Seasonal generation relative to demand',height=330,x_range=FactorRange(factors=[]),y_range=Range1d(0,110),tools='reset,save')
    ratio.y_range.start=0;ratio.yaxis.axis_label='Generation / gross demand (%)';ratio.add_layout(Span(location=100,dimension='width',line_dash='dashed',line_color=INK,line_width=1.4))
    rbar=ratio.vbar('x',top='v',width=.72,source=ratios,fill_color='color',line_color='season_color',line_width=2);hover(ratio,[rbar],[('Zone','@zone'),('Season','@season'),('Production / demand','@v{0.00}%'),('Zone-hours','@n{0,0}')])
    # Render function updates all dependent views from one UTC selection.
    def update():
        if state['busy']: return
        state['busy']=True
        try:
            a,b=pd.Timestamp(start.value).date(),pd.Timestamp(end.value).date()
            if a>b:
                status.text='<div class="error">Start date must be on or before end date. Showing last valid view.</div>';return
            l,h=low.value,high.value
            if l is None or h is None or not np.isfinite([l,h]).all() or l>=h:
                status.text='<div class="error">Enter finite price thresholds with low &lt; high. Showing last valid view.</div>';return
            ss=SEASONS if season.value=='All seasons' else [season.value]
            zsel=[z for z in ZONE if z in zones.value];ssel=[s for s in SOURCE if s in sources.value]
            pc,ec=context(p,a,b,ss),context(e,a,b,ss);pf,ef=focused(pc,ec,state['focus'])
            paired=pf.dropna(subset=['price_dk1','price_dk2']);pcpair=pc.dropna(subset=['price_dk1','price_dk2'])
            ez=ef[ef.price_area.isin(zsel)];em=categories(ez,l,h);validprice=em[em.category.notna()]
            focus_desc='All observations in current date / season filters'
            if state['focus']:
                s=state['focus'];focus_desc=(f"{pd.Timestamp(s['start']).tz_convert(TZ):%Y-%m-%d %H:%M %Z} → {pd.Timestamp(s['end']).tz_convert(TZ):%Y-%m-%d %H:%M %Z} (end exclusive)" if s['kind']=='interval' else f"{s['weekday']} at {s['hour']:02d}:00 local time" if s['kind']=='cycle' else f"All days at {s['hour']:02d}:00 local time" if s['kind']=='hour' else str(s.get('season','Selected observations')))
            status.text=f'<div class="status"><b>Focus:</b> {focus_desc} &nbsp; | &nbsp; {len(paired):,} paired hours · {len(ez):,} selected zone-hours. &nbsp; Price views always retain both zones.</div>'
            dvalid=ez[ez.valid_demand];den=dvalid.consumption.sum();rval=dvalid[SOURCE].sum().sum()/den*100 if den>0 else np.nan
            kpis.text=f'<div class="kpis"><div><small>Mean absolute spread</small><strong>{fmt(paired.abs_spread.mean())}</strong><span>EUR/MWh · hourly pairs</span></div><div><small>Largest hourly spread</small><strong>{fmt(paired.abs_spread.max())}</strong><span>EUR/MWh · absolute</span></div><div><small>Classified generation / demand</small><strong>{fmt(rval)}%</strong><span>Selected zones · all four sources</span></div><div><small>Valid paired hours</small><strong>{len(paired):,}</strong><span>of {len(pf):,} in focus</span></div></div>'
            quality.text=f'<div class="note">Data coverage: {len(ef):,} zone-hours across both zones in focus. Selected energy zones: {len(ez):,}; valid production: {int(ez.valid_mix.sum()):,}; valid production + demand: {int(ez.valid_demand.sum()):,}. Missing/invalid values are excluded, never silently replaced with zero.</div>'
            # Map always compares both zones, independent of energy zone choice.
            vals=[];display=[];counts=[];means=[];cats=[];prices_n=[];cat_counts=[]
            for z in ZONE:
                zz=ef[ef.price_area==z];m=zz.price_eur.mean();means.append(m);prices_n.append(int(zz.price_eur.count()))
                cat_counts.append([int(zz.price_eur.le(l).sum()),int((zz.price_eur.gt(l)&zz.price_eur.le(h)).sum()),int(zz.price_eur.gt(h).sum())])
                cats.append('No price' if pd.isna(m) else 'Low' if m<=l else 'Moderate' if m<=h else 'High')
                if map_metric.value=='Mean price':v=m;n=int(zz.price_eur.count());unit='EUR/MWh'
                elif map_metric.value=='Gross demand (sum)':v=zz.consumption.where(zz.consumption>0).sum(min_count=1);n=int(zz.consumption.gt(0).sum());unit='MWh'
                else:
                    zz=zz[zz.valid_demand];d=zz.consumption.sum();v=zz[SOURCE].sum().sum()/d*100 if d>0 else np.nan;n=len(zz);unit='%'
                vals.append(v);counts.append(n);display.append(fmt(v)+' '+unit if pd.notna(v) else 'No valid data')
            good=[v for v in vals if np.isfinite(v)];baseline=float(np.mean(good)) if len(good)==2 else np.nan
            deviations=[v-baseline for v in vals];mag=max([abs(v) for v in deviations if np.isfinite(v)]+[.01]);mapper.low=-mag;mapper.high=mag;map_cb.title='Δ '+unit
            map_s.data=dict(zone=ZONE,zone_color=[ZONE_COLORS[z] for z in ZONE],xs=xs,ys=ys,metric=deviations,value=display,n=counts,x=mx,y=my,label=[f'{z} · {fmt(v)}' for z,v in zip(ZONE,vals)])
            dots.data=dict(zone=ZONE,zone_color=[ZONE_COLORS[z] for z in ZONE],x=mx,y=my,category=cats,mean=means,color=[CATEGORY_COLORS[c] for c in cats],n=prices_n,label=[f'{z}: {c}' for z,c in zip(ZONE,cats)],low_n=[a[0] for a in cat_counts],moderate_n=[a[1] for a in cat_counts],high_n=[a[2] for a in cat_counts])
            map_legend.text=f'<div class="note">'+' &nbsp; '.join(f'<b>{z}</b> {v}' for z,v in zip(ZONE,display))+f' &nbsp; | &nbsp; Difference DK1 − DK2: {fmt(vals[0]-vals[1])} {unit}. Fill = signed difference from unweighted two-zone mean ({fmt(baseline)} {unit}); symmetric scale. Blue fill above, orange fill below; boundary / symbol outlines identify zones.<br>Symbol classes: '+ ' &nbsp; '.join(f'<span style="color:{CATEGORY_COLORS[c]};background:#fff;font-size:18px">●</span> {c}' for c in CATEGORIES)+f' &nbsp; | &nbsp; thresholds {l:.2f} / {h:.2f} EUR/MWh. Classifies zone means, not individual hours.</div>'
            # Timeline: preserve missing/nonadjacent intervals by adding NaNs at gaps.
            res=resolution.value
            agg=binned(pcpair,res,['price_dk1','price_dk2'])
            fagg=binned(paired,res,['price_dk1','price_dk2'])
            if not agg.empty:
                # Add empty bins only across filtered gaps; nan breaks lines. UTC boundaries are explicit.
                merged=agg.merge(fagg[['bin','price_dk1','price_dk2']].rename(columns={'price_dk1':'focus1','price_dk2':'focus2'}),on='bin',how='left') if not fagg.empty else agg.assign(focus1=np.nan,focus2=np.nan)
                if not state['focus']:merged[['focus1','focus2']]=np.nan
                # insert gap sentinel at end of preceding bin; not selectable (n=0)
                gaps=merged.bin.ne(merged.end.shift()) & merged.index.to_series().gt(0)
                if gaps.any():
                    prev=merged.shift().loc[gaps,'end']; gap=pd.DataFrame({'bin':prev,'end':prev,'label':'No observations','n':0,'price_dk1':np.nan,'price_dk2':np.nan,'focus1':np.nan,'focus2':np.nan})
                    merged=pd.concat([merged,gap],ignore_index=True).sort_values('bin')
                timeline.data=dict(x=ms(merged.bin),start=ms(merged.bin),end=ms(merged.end),label=merged.label.tolist(),n=merged.n.tolist(),price_dk1=numbers(merged.price_dk1),price_dk2=numbers(merged.price_dk2),focus1=numbers(merged.focus1),focus2=numbers(merged.focus2))
            else: timeline.data={k:[] for k in timeline.data}
            context_key=(a,b,season.value,res)
            if context_key!=state['context_key']:
                if len(agg):timefig.x_range.start=ms([agg.bin.iloc[0]])[0];timefig.x_range.end=ms([agg.end.iloc[-1]])[0]
                else:timefig.x_range.start=ms([pd.Timestamp(a,tz=TZ)])[0];timefig.x_range.end=ms([pd.Timestamp(b,tz=TZ)+pd.DateOffset(days=1)])[0]
                timefig.x_range.reset_start=timefig.x_range.start;timefig.x_range.reset_end=timefig.x_range.end;state['context_key']=context_key
            for i,z in enumerate(ZONE):lines[i].glyph.line_color=GRAY if state['focus'] else ZONE_COLORS[z];markers[i].glyph.fill_color=GRAY if state['focus'] else ZONE_COLORS[z];markers[i].glyph.line_color=GRAY if state['focus'] else ZONE_COLORS[z]
            # Keep contextual extremes and weekday heatmap selectable, even while focus is active.
            t=pcpair[pcpair.abs_spread.ge(threshold.value or 0)].nlargest(20,'abs_spread').copy();labs=t.local.dt.strftime('%Y-%m-%d %H:%M %Z').tolist();extreme.y_range.factors=labs[::-1]
            active=t.timestamp_utc.isin(paired.timestamp_utc);ev.data=dict(label=labs,signed=numbers(t.spread),absolute=numbers(t.abs_spread),left=numbers(t.spread.clip(upper=0)),right=numbers(t.spread.clip(lower=0)),color=[(ZONE_COLORS['DK1'] if v>=0 else ZONE_COLORS['DK2']) if ok else GRAY for v,ok in zip(t.spread,active)],utc=ms(t.timestamp_utc),dk1=numbers(t.price_dk1),dk2=numbers(t.price_dk2),focus_label=['In focus' if ok else 'Context' for ok in active])
            extreme.title.text='V2 · Top 20 absolute hourly price differences' if len(t) else 'V2 · No events meet the current spread threshold'
            # Context overview shows all current date+season; active cycle is highlighted by selection.
            key='abs_spread' if spread_mode.value=='Absolute' else 'spread';grid=price_grid(pcpair,key);cnt=pcpair.groupby(['weekday','hour']).size();values=grid.to_numpy().flatten();finite=values[np.isfinite(values)];scale=max(1,float(np.max(np.abs(finite))) if finite.size else 1)
            hm_mapper.palette=SEQ if key=='abs_spread' else DIV;hm_mapper.low=0 if key=='abs_spread' else -scale;hm_mapper.high=scale
            fc=paired.groupby(['weekday','hour']).size();fcounts=[int(fc.get((d,i),0)) for d in WEEKDAYS for i in range(24)];hs.data=dict(day=[d for d in WEEKDAYS for _ in range(24)],hour=[f'{i:02d}' for _ in WEEKDAYS for i in range(24)],value=values.tolist(),n=[int(cnt.get((d,i),0)) for d in WEEKDAYS for i in range(24)],focus_n=fcounts,outline=[INK if state['focus'] and n else 'white' for n in fcounts],alpha=[1 if not state['focus'] or n else .25 for n in fcounts])
            heat.title.text='V3 · Weekday × hour context (outlined cells = focus)' if state['focus'] else 'V3 · Weekday × hour price spread'
            # Annual + seasonal summary of focus, with zero baseline.
            ag=paired.groupby(['year','season']).abs_spread.agg(['mean','count']);annual_rows=[]
            for y in sorted(paired.year.unique()):
                for se in ['Annual']+SEASONS:
                    if se=='Annual':v=paired.loc[paired.year==y,'abs_spread'];m,n=v.mean(),len(v)
                    elif (y,se) in ag.index:m,n=ag.loc[(y,se),['mean','count']]
                    else:m,n=np.nan,0
                    annual_rows.append(((str(y),se),m,int(n),str(y),se,year_color(y) if se=='Annual' else SEASON_COLORS[se]))
            annual.x_range.factors=[x[0] for x in annual_rows];annual_s.data=dict(x=[x[0] for x in annual_rows],v=[x[1] for x in annual_rows],n=[x[2] for x in annual_rows],year=[x[3] for x in annual_rows],season=[x[4] for x in annual_rows],color=[x[5] for x in annual_rows],year_color=[year_color(x[3]) for x in annual_rows])
            extra.update(pcpair,paired,bool(state['focus']))
            advanced.update(pcpair,paired,ef,ez,zsel,ssel,l,h,bool(state['focus']))
            # RQ2 price groups: original four-source denominator, with explicit counts.
            mm=grouped_mix(validprice,['price_area','category']).reindex(pd.MultiIndex.from_product([zsel,CATEGORIES],names=['price_area','category']))
            mdata=dict(x=list(mm.index),zone=[i[0] for i in mm.index],category=[i[1] for i in mm.index],n=mm.n.fillna(0).astype(int).tolist());bottom=np.zeros(len(mm))
            for s in SOURCE:
                v=mm[s].to_numpy(dtype=float);mdata[s]=v.tolist();mdata[s+'_base']=np.where(np.isfinite(v),bottom,np.nan).tolist();mdata[s+'_top']=np.where(np.isfinite(v),bottom+v,np.nan).tolist();
                if s in ssel:bottom+=np.nan_to_num(v)
                mix_render[SOURCE.index(s)].visible=s in ssel
            mix.x_range.factors=list(mm.index);mixs.data=mdata
            # V5 two small multiples, fixed [0,100] scale, missing distinct from zero.
            mode=mix_mode.value;chosen=analysis_source.value
            for i,z in enumerate(ZONE):
                hmfig[i].visible=z in zsel
                zz=validprice[validprice.price_area==z] if mode.startswith('RQ2') else ez[ez.price_area==z]
                gg=grouped_mix(zz,['season','category'] if mode.startswith('RQ2') else ['season'])
                cols=CATEGORIES if mode.startswith('RQ2') else [LABEL[s] for s in ssel]
                if mode.startswith('RQ2'):
                    selected=chosen if chosen in SOURCE else None
                    hmfig[i].title.text=f'V5 · {z} · {LABEL[selected] if selected else "All classified"} share by price'
                else:hmfig[i].title.text=f'V5 · {z} · seasonal source composition'
                vals2=[];counts2=[]
                for se in SEASONS:
                    for cat in cols:
                        idx=(se,cat) if mode.startswith('RQ2') else se
                        if idx not in gg.index:v,n=np.nan,0
                        else:
                            rec=gg.loc[idx];n=int(rec['n']);v=(rec[chosen] if chosen in SOURCE else rec[SOURCE].sum(min_count=len(SOURCE))) if mode.startswith('RQ2') else rec[next(s for s in SOURCE if LABEL[s]==cat)]
                        vals2.append(v);counts2.append(n)
                hmfig[i].x_range.factors=cols;hms[i].data=dict(x=cols*len(SEASONS),season=[s for s in SEASONS for _ in cols],v=vals2,n=counts2,season_color=[SEASON_COLORS[s] for s in SEASONS for _ in cols])
            # V6: shared scale, exact interval lengths, contiguous step areas, no fabricated values.
            ymax=1;lefts=[];rights=[]
            resg=res;valid_zone=ez[ez.valid_demand]
            if res=='Hourly' and valid_zone.groupby('price_area').size().max()>4000:resg='Daily'
            if resg=='Daily' and valid_zone.date.nunique()>400:resg='Weekly'
            if state['focus'] and state['focus']['kind']=='interval' and pd.Timestamp(state['focus']['end'])-pd.Timestamp(state['focus']['start'])<=pd.Timedelta(hours=48):resg='Hourly'
            for i,z in enumerate(ZONE):
                genfig[i].visible=z in zsel;gen_notes[i].visible=z in zsel
                zz=ez[(ez.price_area==z)&ez.valid_demand]
                gg=binned(zz,resg,SOURCE+['consumption'],'sum');left=ms(gg.bin) if len(gg) else [];right=ms(gg.end) if len(gg) else []
                if left:lefts.append(min(left));rights.append(max(right))
                gdata=dict(left=left,right=right,x=[(a+b)/2 for a,b in zip(left,right)],label=gg.label.tolist(),n=gg.n.tolist(),consumption=numbers(gg.consumption));bottom=np.zeros(len(gg))
                for j,s in enumerate(SOURCE):
                    v=gg[s].to_numpy(dtype=float);gdata[s]=v.tolist();gdata[s+'_base']=bottom.tolist();gdata[s+'_top']=(bottom+v).tolist();gen_render[i][j].visible=s in ssel
                    if s in ssel:bottom+=v
                gens[i].data=gdata;xx=[];yy=[]
                for run in split_runs(gg):
                    x1=ms(run.bin);x2=ms(run.end);xx.append([v for a,b in zip(x1,x2) for v in (a,b)]);yy.append([v for q in run.consumption for v in (q,q)])
                demand_render[i].data=dict(xs=xx,ys=yy)
                if len(gg):ymax=max(ymax,float(np.max(bottom)),float(gg.consumption.max()))
                genfig[i].title.text=f'V6 · {z} · {resg.lower()} selected energy vs demand';gen_notes[i].text=f'<div class="note">{len(zz):,} valid hours; {len(gg):,} bins. '+(f'Automatic {resg.lower()} view for readability / short event detail. ' if resg!=res else '')+'Totals cover only selected hours (partial bins possible). Gaps are not zero production.</div>'
            shared_y.end=ymax*1.08
            if lefts:shared_x.start=min(lefts);shared_x.end=max(rights);shared_x.reset_start=shared_x.start;shared_x.reset_end=shared_x.end
            else:shared_x.start=timefig.x_range.start;shared_x.end=timefig.x_range.end
            gg=grouped_demand(ez,['season','price_area']).reindex(pd.MultiIndex.from_product([SEASONS,zsel],names=['season','price_area']));chosen=analysis_source.value
            ratio.x_range.factors=list(gg.index);ratios.data=dict(x=list(gg.index),v=numbers(gg[chosen]),n=gg.n.fillna(0).astype(int).tolist(),zone=[x[1] for x in gg.index],season=[x[0] for x in gg.index],color=[ZONE_COLORS[x[1]] for x in gg.index],season_color=[SEASON_COLORS[x[0]] for x in gg.index]);ratio.title.text=f'V7 · {LABEL.get(chosen,"All classified generation")} relative to demand by season';ratio.y_range.end=max(110,float(gg[chosen].max())*1.08) if gg[chosen].notna().any() else 110
        finally:state['busy']=False
    # Interaction callbacks. Keep the primary context independent of linked focus.
    def change(attr,old,new):
        if not state['updating'] and not state['busy']:update()
    def context_change(attr,old,new):
        if not state['updating'] and not state['busy']:
            state['focus']=None;update()
    def apply_focus(selection):
        if state['busy'] or state['updating']:return
        state['focus']=selection;state['updating']=True
        try:
            for s in [timeline,ev,hs,extra.wheel,extra.tiles,advanced.spiral]:s.selected.indices=[]
        finally:state['updating']=False
        update()
    def brush_cb(attr,old,new):
        if state['busy'] or state['updating'] or not new:return
        inds=[i for i in new if timeline.data['n'][i]>0]
        if inds:apply_focus({'kind':'interval','start':pd.to_datetime(min(timeline.data['start'][i] for i in inds),unit='ms',utc=True).isoformat(),'end':pd.to_datetime(max(timeline.data['end'][i] for i in inds),unit='ms',utc=True).isoformat()})
    def event_cb(attr,old,new):
        if state['busy'] or state['updating'] or not new:return
        t=pd.to_datetime(ev.data['utc'][new[-1]],unit='ms',utc=True);apply_focus({'kind':'interval','start':t.isoformat(),'end':(t+pd.Timedelta(hours=1)).isoformat()})
    def heat_cb(attr,old,new):
        if state['busy'] or state['updating'] or not new:return
        i=new[-1]
        if hs.data['n'][i]:apply_focus({'kind':'cycle','weekday':hs.data['day'][i],'hour':int(hs.data['hour'][i])})
    def wheel_cb(attr,old,new):
        if state['busy'] or state['updating'] or not new:return
        i=new[-1]
        if extra.wheel.data['n'][i]:apply_focus({'kind':'hour','hour':int(extra.wheel.data['hour'][i])})
    def tile_cb(attr,old,new):
        if state['busy'] or state['updating'] or not new:return
        i=new[-1]
        if extra.tiles.data['n'][i]:
            t=pd.Timestamp(extra.tiles.data['date'][i],tz=TZ)
            apply_focus({'kind':'interval','start':t.tz_convert('UTC').isoformat(),'end':(t+pd.DateOffset(days=1)).tz_convert('UTC').isoformat()})
    extra.wheel.selected.on_change('indices',wheel_cb)
    extra.tiles.selected.on_change('indices',tile_cb)
    extra.year.on_change('value',change)
    def spiral_cb(attr,old,new):
        if state['busy'] or state['updating'] or not new:return
        i=new[-1]
        if advanced.spiral.data['n'][i]:
            t=pd.Period(advanced.spiral.data['month'][i],freq='M')
            a=t.start_time.tz_localize(TZ).tz_convert('UTC');b=(t+1).start_time.tz_localize(TZ).tz_convert('UTC')
            apply_focus({'kind':'interval','start':a.isoformat(),'end':b.isoformat()})
    advanced.spiral.selected.on_change('indices',spiral_cb)
    def zone_cb(source):
        def cb(attr,old,new):
            if state['busy'] or state['updating'] or not new:return
            zones.value=[source.data['zone'][new[-1]]];source.selected.indices=[]
        return cb
    for w in [start,end,season]:w.on_change('value',context_change)
    for w in [resolution,zones,sources,low,high,threshold,spread_mode,map_metric,mix_mode,analysis_source]:w.on_change('value',change)
    for name,w in dict(start=start,end=end,resolution=resolution,season=season,zones=zones,sources=sources,low=low,high=high,threshold=threshold,spread_mode=spread_mode,map_metric=map_metric,mix_mode=mix_mode,analysis_source=analysis_source).items():w.name=name
    for name,obj in dict(timeline=timeline,events=ev,heat=hs,mix=mixs,ratios=ratios,map=map_s,dots=dots,status=status,kpis=kpis).items():obj.name=name
    timeline.selected.on_change('indices',brush_cb);ev.selected.on_change('indices',event_cb);hs.selected.on_change('indices',heat_cb);map_s.selected.on_change('indices',zone_cb(map_s));dots.selected.on_change('indices',zone_cb(dots))
    for ds in advanced.dot_sources:ds.selected.on_change('indices',zone_cb(ds))
    clear.on_click(lambda:apply_focus(None))
    def reset_all():
        state['updating']=True
        try:
            state['focus']=None;state['context_key']=None
            for w,v in [(start,first),(end,last),(resolution,'Daily'),(season,'All seasons'),(zones,ZONE),(sources,SOURCE),(low,lo),(high,hi),(threshold,0),(spread_mode,'Absolute'),(map_metric,'Mean price'),(mix_mode,'RQ2: season × price'),(analysis_source,'total_wind'),(extra.year,str(extra.years[-1]))]:w.value=v
            for s in [timeline,ev,hs,map_s,dots,extra.wheel,extra.tiles,advanced.spiral,*advanced.dot_sources]:s.selected.indices=[]
        finally:state['updating']=False
        update()
    reset.on_click(reset_all)
    header=Div(text='<div class="header"><div class="eyebrow">ENERSCOPE / VISUAL ANALYTICS</div><h1>Danish electricity market explorer</h1><p>2022–2024 · DK1 and DK2 · Compare prices, explore production composition, relate generation to demand.</p><div class="story">01 &nbsp; Locate price divergence &nbsp; → &nbsp; 02 &nbsp; Explore the production mix &nbsp; → &nbsp; 03 &nbsp; Compare with demand</div></div>',sizing_mode='stretch_width')
    helptext=note('How to explore: drag horizontally across the price timeline (box-select tool active), click an extreme spread bar, or click a weekday/hour cell. The lower analytical views recompute from those same UTC hours; grey price marks and dim heatmap cells retain context. Date or season changes clear the linked focus. Clear linked selection to return to the overview. Tap a map zone to filter energy views; RQ1 always uses both zones.')
    # Keep controls in a sticky, independently scrollable sidebar. The same
    # widget objects are reused, so Python callbacks and analytical state are unchanged.
    from bokeh.models import InlineStyleSheet
    def sidebar_heading(title):
        return Div(text=f'<div style="font-weight:700;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#53677A;border-top:1px solid #DCE5ED;padding-top:10px">{title}</div>',sizing_mode='stretch_width')
    controls=[start,end,resolution,season,zones,sources,analysis_source,low,high,threshold,spread_mode,map_metric,mix_mode,reset,clear]
    for w in controls:
        w.width=None
        w.sizing_mode='stretch_width'
    sidebar=column(
        Div(text='<div style="font-weight:750;font-size:19px;color:#153348">Explore &amp; filter</div><div style="font-size:12px;color:#53677A;margin-top:3px">Always available while scrolling</div>',sizing_mode='stretch_width'),
        reset,clear,status,sidebar_heading('Time & region'),start,end,resolution,season,zones,sidebar_heading('Colour key'),Div(text=color_key([('Seasons',SEASON_COLORS),('Years',YEAR_COLORS),('Zones',ZONE_COLORS)]),sizing_mode='stretch_width',name='categorical_color_key'),
        sidebar_heading('Energy sources'),sources,analysis_source,
        sidebar_heading('Price & composition'),low,high,threshold,spread_mode,mix_mode,
        sidebar_heading('Geographical view'),map_metric,
        width=280,spacing=8,align='start',name='filter_sidebar',css_classes=['filter-sidebar'],
        stylesheets=[InlineStyleSheet(css="""
            :host { position: sticky !important; top: 12px; align-self: flex-start !important;
              max-height: calc(100dvh - 24px) !important; overflow-y: auto !important;
              overflow-x: hidden; box-sizing: border-box; padding: 14px; background: #fff;
              border: 1px solid #dce5ed; border-radius: 12px; z-index: 20;
              box-shadow: 0 2px 10px rgba(23,45,65,.07); scrollbar-width: thin; }
            @media (max-width: 900px) { :host {position: static !important; width: 100% !important;
              max-height: 48vh !important; flex: 0 0 auto !important; } }
        """)])
    main_content=column(helptext,kpis,
        panel('Geographical overview','Two area-level summaries; select a zone on either map. Choropleth colour encodes relative value (centred on the two-zone mean). Both maps retain the comparison.'),card(row(mp,dm,sizing_mode='stretch_width'),map_legend,note('Simplified land-only map from GSHHG/Basemap coastline and country-border data; not official bidding-zone boundary polygons. One representative symbol per zone; no plant locations or within-zone price measurements.')),
        panel('RQ1 · When are the largest price differences?','Compare price trends, find hourly extremes and explore recurring or seasonal divergence.'),card(timefig),row(card(extreme),card(heat,annual,Div(text=color_key([('Seasonal bar fill',SEASON_COLORS),('Annual bar / year outline',YEAR_COLORS)]),sizing_mode='stretch_width')),sizing_mode='stretch_width'),card(extra.layout),
        panel('RQ2 · How does production composition vary with price?','Compare common price categories across zones. The thresholds are pooled Q25/Q75 by default and adjustable; categories are defined for hourly prices before aggregation.'),card(advanced.dot_layout),card(mix,note('Bars use shares of the sum of all four classified sources. Hidden sources leave their share unshown, not renormalized. Grey heatmap cells = no data; pale blue/white = near zero. Heatmap borders identify seasons.')),row(*[card(f) for f in hmfig],sizing_mode='stretch_width'),
        panel('RQ3 · How does production compare with demand?','Compare selected energy sources against gross electricity consumption. Area charts use step intervals; small multiples share the same vertical scale.'),row(*[card(f,n) for f,n in zip(genfig,gen_notes)],sizing_mode='stretch_width'),card(advanced.monthly_layout),card(ratio,note('Bar fill identifies zone; outline identifies season. Dashed 100% line = generation equivalent to demand. Ratios above 100% are possible. Local generation is not the actual consumed mix; imports and exports are not traced.')),quality,
        note('Sources: uploaded Energinet feature-engineered files. Classified generation = wind + solar + thermal + hydro; excludes unknown production and separately recorded self-consumption. Thermal is not necessarily fossil. Associations are descriptive, not causal. All calendar patterns use Europe/Copenhagen; chart axes are UTC.'))
    main_content.name='chart_content';main_content.min_width=0;main_content.sizing_mode='stretch_width'
    workspace=row(sidebar,main_content,sizing_mode='stretch_width',spacing=14,align='start',name='workspace',
        stylesheets=[InlineStyleSheet(css="""
          :host { align-items: flex-start; overflow: visible !important; }
          @media (max-width: 900px) { :host { flex-direction: column !important; } }
        """)])
    layout=column(header,workspace,sizing_mode='stretch_width',margin=(12,18,16,18),css_classes=['app'])
    doc.title='EnerScope | Danish electricity market explorer';doc.add_root(layout)
    update()
    return dict(update=update,state=state,controls=dict(calendar_year=extra.year,start=start,end=end,resolution=resolution,season=season,zones=zones,sources=sources,low=low,high=high,threshold=threshold,spread_mode=spread_mode,map_metric=map_metric,mix_mode=mix_mode,analysis_source=analysis_source),sources=dict(annual=annual_s,spiral=advanced.spiral,price_dots=advanced.dot_sources,monthly_balance=advanced.monthly_sources,wheel=extra.wheel,tiles=extra.tiles,yearly=extra.annual_sources,timeline=timeline,events=ev,heat=hs,mix=mixs,heatmaps=hms,generation=gens,ratios=ratios,map=map_s,dots=dots),monthly_range=advanced.monthly_range,monthly_plots=advanced.monthly_plots,status=status,kpis=kpis,reset=reset_all,apply_focus=apply_focus)
