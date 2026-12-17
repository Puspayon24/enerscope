"""Task-specific course chart extensions. No invented intra-zone measurements."""
import calendar
import numpy as np
import pandas as pd
from bokeh.layouts import column, row
from bokeh.models import (ColumnDataSource, Range1d, LinearColorMapper, ColorBar,
                          HoverTool, TapTool, LabelSet, NumeralTickFormatter, Div, TabPanel)
from bokeh.transform import transform, dodge
from bokeh.palettes import Blues9
from data_model import TZ, ZONE, SOURCE, LABEL, CATEGORIES, categories, ZONE_COLORS, SEASON_COLORS, MONTH_SEASON, year_color
MONTHS = list(calendar.month_abbr)[1:]
PRICE_COLORS = {'Low':'#a6cee3','Moderate':'#4285b5','High':'#17457c'}

class AdvancedViews:
    def __init__(self, plot, note, years, xs, ys, mx, my):
        self.years=list(map(int,years))
        self.periods=pd.period_range(f'{self.years[0]}-01',f'{self.years[-1]}-12',freq='M')
        k=np.arange(len(self.periods)); a=k*np.pi/6; r=.35+.043*k
        self.spiral_x=r*np.sin(a); self.spiral_y=r*np.cos(a)
        self.spiral=ColumnDataSource(dict(x=[],y=[],month=[],season=[],value=[],focus_value=[],n=[],focus_n=[],alpha=[],outline=[],focus_ring=[]),name='seasonal_spiral')
        self.spiral_mapper=LinearColorMapper(palette=list(reversed(Blues9)),low=0,high=1,nan_color='#D9E1E8')
        f=plot('Seasonal spiral · monthly mean absolute price spread',height=520,x_range=Range1d(-2.28,2.28),y_range=Range1d(-2.28,2.28),tools='reset,save')
        f.css_classes=['spiral-chart'];f.width=590;f.sizing_mode='fixed';f.align='center';f.axis.visible=False;f.grid.visible=False;f.min_border_left=15;f.min_border_right=15;f.min_border_top=15;f.min_border_bottom=15
        angles=np.arange(12)*np.pi/6
        for theta in angles:f.line([0,2.04*np.sin(theta)],[0,2.04*np.cos(theta)],line_color='#E2E8F0')
        for i,year in enumerate(self.years):
            step=np.linspace(i*12,min((i+1)*12,len(k)-1),200); radius=.35+.043*step; angle=step*np.pi/6
            f.line(radius*np.sin(angle),radius*np.cos(angle),line_color=year_color(year),line_width=2.5)
        labels=ColumnDataSource(dict(x=2.14*np.sin(angles),y=2.14*np.cos(angles),label=MONTHS))
        f.add_layout(LabelSet(x='x',y='y',text='label',source=labels,text_font_size='11px',text_align='center',text_baseline='middle'))
        yl=ColumnDataSource(dict(x=[self.spiral_x[i] for i in range(0,len(k),12)],y=[self.spiral_y[i] for i in range(0,len(k),12)],label=[str(y) for y in self.years],color=[year_color(y) for y in self.years]))
        f.add_layout(LabelSet(x='x',y='y',text='label',source=yl,text_color='color',x_offset=10,y_offset=11,text_font_size='10px',text_font_style='bold',background_fill_color='white',background_fill_alpha=.85))
        rr=f.scatter('x','y',source=self.spiral,size=18,fill_color=transform('value',self.spiral_mapper),fill_alpha='alpha',line_color='outline',line_width=3)
        f.scatter('x','y',source=self.spiral,size=24,fill_alpha=0,line_color='#172D41',line_alpha='focus_ring',line_width=2)
        f.add_tools(TapTool(renderers=[rr]),HoverTool(renderers=[rr],tooltips=[('Month','@month'),('Season','@season'),('Context mean','@value{0.00} EUR/MWh'),('Focus mean','@focus_value{0.00} EUR/MWh'),('Context hours','@n{0,0}'),('Focus hours','@focus_n{0,0}')]))
        f.add_layout(ColorBar(color_mapper=self.spiral_mapper,title='EUR/MWh',width=10),'right')
        self.spiral_note=Div(sizing_mode='stretch_width')
        self.spiral_tab=TabPanel(title='Seasonal spiral',child=column(f,note('Read clockwise: January at the top, one turn per year, earliest year inside. Radius encodes elapsed months; dot fill encodes mean hourly |DK1 − DK2|, dot outline identifies season and spiral path identifies year. Dark outer ring = linked focus. Compare aligned months across turns. Tap a populated month to link its local calendar interval to every RQ. Grey = no context data; faded = outside focus.'),self.spiral_note,sizing_mode='stretch_width'))
        self.dot_sources=[]; maps=[]
        base=ColumnDataSource(dict(xs=xs,ys=ys))
        for cat in CATEGORIES:
            ds=ColumnDataSource(dict(zone=ZONE,x=mx,y=my,category=[cat]*2,n=[0]*2,total=[0]*2,zone_color=[ZONE_COLORS[z] for z in ZONE],pct=[np.nan]*2,size=[0.]*2,label=['','']),name=f'price_dots_{cat.lower()}');self.dot_sources.append(ds)
            m=plot(f'{cat} price hours',height=290,x_range=Range1d(4.25,8.75),y_range=Range1d(54.25,58.0),match_aspect=True,tools='reset,save')
            m.axis.visible=False;m.grid.visible=False;m.min_border_left=5;m.min_border_right=5
            m.multi_polygons('xs','ys',source=base,fill_color='#edf2f6',line_color='#9baab6',line_width=1)
            d=m.scatter('x','y',source=ds,size='size',fill_color=PRICE_COLORS[cat],line_color='zone_color',fill_alpha=.93,line_width=2.8)
            m.add_layout(LabelSet(x='x',y='y',text='label',source=ds,text_color='zone_color',text_align='center',y_offset=-31,text_font_size='10px',background_fill_color='white',background_fill_alpha=.9))
            m.add_tools(TapTool(renderers=[d]),HoverTool(renderers=[d],tooltips=[('Zone','@zone'),('Price category','@category'),('Matching hours','@n{0,0}'),('Valid priced hours','@total{0,0}'),('Share of zone hours','@pct{0.00}%')]))
            maps.append(m)
        self.dot_note=Div(sizing_mode='stretch_width')
        self.dot_layout=column(row(*maps,sizing_mode='stretch_width',css_classes=['category-maps']),self.dot_note,note('Circle area is proportional to the percentage of valid priced hours in that zone; the same scale is used in all three panels (100% = 46 px diameter). Outlines and labels identify zones; labels give exact shares; zero has no circle, no data is labelled separately. Symbols are representative zone locations, not individual plants or observations. Tap a nonzero dot to select its zone for energy views. Both zones remain visible for comparison.'),sizing_mode='stretch_width')
        self.monthly_sources={};self.monthly_plots={};self.monthly_range=Range1d(0,1)
        panels=[]
        for year in self.years:
            year_panels=[]
            for z in ZONE:
                ds=ColumnDataSource(dict(month=MONTHS,year=[year]*12,zone=[z]*12,season=[MONTH_SEASON[m] for m in range(1,13)],season_color=[SEASON_COLORS[MONTH_SEASON[m]] for m in range(1,13)],generation=[np.nan]*12,demand=[np.nan]*12,n=[0]*12),name=f'monthly_balance_{year}_{z}');self.monthly_sources[(year,z)]=ds
                f=plot(f'{year} · {z}',height=260,x_range=MONTHS,y_range=self.monthly_range,tools='reset,save')
                f.title.text_color=year_color(year);f.yaxis.axis_label='Energy (GWh)';f.yaxis.formatter=NumeralTickFormatter(format='0,0');f.xaxis.major_label_orientation=.8;f.xgrid.grid_line_color=None
                b=f.vbar(x=dodge('month',-.19,range=f.x_range),top='generation',bottom=0,width=.36,source=ds,fill_color=ZONE_COLORS[z],line_color='season_color',line_width=2,legend_label=f'{z} generation')
                d=f.vbar(x=dodge('month',.19,range=f.x_range),top='demand',bottom=0,width=.36,source=ds,fill_color='#354E63',line_color=None,legend_label='Gross demand')
                f.add_tools(HoverTool(renderers=[b,d],tooltips=[('Zone','@zone'),('Month','@month @year'),('Season','@season'),('Selected generation','@generation{0,0.00} GWh'),('Gross demand','@demand{0,0.00} GWh'),('Valid selected hours','@n{0,0}')]))
                f.legend.location='top_left';f.legend.orientation='horizontal';f.legend.label_text_font_size='9px';f.legend.spacing=5;f.legend.padding=3;f.legend.background_fill_alpha=.9
                lg=f.legend[0];f.center.remove(lg);f.add_layout(lg,'above')
                self.monthly_plots[(year,z)]=f;year_panels.append(f)
            panels.append(row(*year_panels,sizing_mode='stretch_width',css_classes=[f'monthly-row-{year}']))
        self.monthly_note=Div(sizing_mode='stretch_width')
        self.monthly_layout=column(self.monthly_note,*panels,note('Year labels use year colours, generation bars use zone colours with seasonal outlines, and gross demand is dark slate. Every panel uses the same zero-based vertical scale. Bars sum hourly MWh and divide by 1,000 for GWh. Missing months are blank. Date, season and linked selections can produce partial months: compare the valid-hour counts in tooltips. Demand is unchanged by production-source hiding. Local generation is not consumption-source attribution.'),sizing_mode='stretch_width')

    def update(self,pc,pf,ef,ez,selected_zones,selected_sources,low,high,active):
        def month_agg(d):
            return d.groupby(d.local.dt.tz_localize(None).dt.to_period('M')).abs_spread.agg(['mean','count']).reindex(self.periods)
        c,f=month_agg(pc),month_agg(pf); n=c['count'].fillna(0).astype(int); fn=f['count'].fillna(0).astype(int)
        v=c['mean'].to_numpy();self.spiral_mapper.high=max(1,float(np.nanmax(v))) if np.isfinite(v).any() else 1
        season=MONTH_SEASON
        self.spiral.data=dict(x=self.spiral_x.tolist(),y=self.spiral_y.tolist(),month=[str(p) for p in self.periods],season=[season[p.month] for p in self.periods],value=v.tolist(),focus_value=f['mean'].tolist(),n=n.tolist(),focus_n=fn.tolist(),alpha=[1 if not active or i else .25 for i in fn],outline=[SEASON_COLORS[season[p.month]] if count else '#9BAAB6' for p,count in zip(self.periods,n)],focus_ring=[1 if active and i else 0 for i in fn])
        seasonal=pc.groupby(['year','season']).abs_spread.mean()
        peaks=[]
        for year in self.years:
            if year in seasonal.index.get_level_values(0):
                values=seasonal.loc[year].dropna()
                if len(values):peaks.append(f'{year}: {values.idxmax()} ({values.max():.2f} EUR/MWh)')
        self.spiral_note.text='<div class="note"><b>Highest mean among seasons present in current context:</b> '+(' · '.join(peaks) if peaks else 'No valid observations')+'. This is descriptive; recurrence is not assumed.</div>'
        priced=categories(ef,low,high); priced=priced[priced.category.notna()]
        counts=priced.groupby(['price_area','category'],observed=True).size(); totals=priced.groupby('price_area').size()
        for cat,ds in zip(CATEGORIES,self.dot_sources):
            n=[int(counts.get((z,cat),0)) for z in ZONE];total=[int(totals.get(z,0)) for z in ZONE];pct=[100*a/b if b else np.nan for a,b in zip(n,total)]
            old=ds.data;ds.data=dict(zone=ZONE,x=list(old['x']),y=list(old['y']),category=[cat]*2,n=n,total=total,zone_color=[ZONE_COLORS[z] for z in ZONE],pct=pct,size=[46*np.sqrt(a/100) if np.isfinite(a) else 0 for a in pct],label=[f'{z}: {a:.1f}%' if np.isfinite(a) else f'{z}: no data' for z,a in zip(ZONE,pct)])
        self.dot_note.text=f'<div class="note"><b>Hourly price categories:</b> Low ≤ {low:.2f}; Moderate &gt; {low:.2f} and ≤ {high:.2f}; High &gt; {high:.2f} EUR/MWh. Counts use the current date, season and linked focus, across both zones.</div>'
        d=ez[ez.valid_demand].copy();d['month_no']=d.local.dt.month
        largest=1.
        for (year,z),ds in self.monthly_sources.items():
            self.monthly_plots[(year,z)].visible=z in selected_zones
            part=d[(d.year==year)&(d.price_area==z)]; groups=part.groupby('month_no');vals=groups[SOURCE+['consumption']].sum(min_count=1).reindex(range(1,13)); nn=groups.size().reindex(range(1,13),fill_value=0)
            gen=vals[selected_sources].sum(axis=1,min_count=len(selected_sources))/1000 if selected_sources else pd.Series(np.nan,index=vals.index)
            demand=vals.consumption/1000
            largest=max([largest]+[float(x) for x in [gen.max(),demand.max()] if np.isfinite(x)])
            ds.data=dict(month=MONTHS,year=[year]*12,zone=[z]*12,season=[MONTH_SEASON[m] for m in range(1,13)],season_color=[SEASON_COLORS[MONTH_SEASON[m]] for m in range(1,13)],generation=gen.tolist(),demand=demand.tolist(),n=nn.astype(int).tolist())
        self.monthly_range.end=largest*1.12;self.monthly_range.reset_end=self.monthly_range.end
        self.monthly_note.text='<div class="note"><b>Monthly generation versus demand</b> · Selected sources: '+(', '.join(LABEL[s] for s in selected_sources) if selected_sources else 'None (generation bars hidden)')+' · '+(', '.join(selected_zones) if selected_zones else 'No zones selected')+'.</div>'
