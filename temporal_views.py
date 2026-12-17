"""Additional course-guided temporal views. All calculations use paired UTC hours."""
import calendar
import numpy as np
import pandas as pd
from bokeh.layouts import column, row
from bokeh.models import (ColumnDataSource, Range1d, LinearColorMapper, ColorBar,
                          HoverTool, TapTool, Select, LabelSet, Span, TabPanel, Tabs)
from bokeh.transform import transform
from bokeh.palettes import Blues9
from data_model import TZ, year_color, season_color

class TemporalViews:
    def __init__(self, plot, note, years):
        self.years=list(map(int,years)); self.year=Select(title='Calendar year',options=[str(y) for y in self.years],value=str(self.years[-1]),width=150)
        self.wheel=ColumnDataSource(dict(x=[],y=[],hour=[],value=[],n=[],focus_n=[],color=[],alpha=[]),name='time_wheel')
        self.rings=ColumnDataSource(dict(x=[],y=[],label=[]))
        self.wheel_line=ColumnDataSource(dict(x=[],y=[]))
        self.wheel_plot=plot('Time wheel · mean absolute spread by local hour',height=445,x_range=Range1d(-1.32,1.32),y_range=Range1d(-1.32,1.32),match_aspect=True,tools='reset,save')
        f=self.wheel_plot;f.sizing_mode='fixed';f.width=520;f.height=555;f.match_aspect=False;f.align='center';f.axis.visible=False;f.grid.visible=False;f.min_border_left=24;f.min_border_right=24;f.min_border_top=24;f.min_border_bottom=24
        a=np.linspace(0,2*np.pi,121)
        for r in [.25,.5,.75,1.0]:f.line(r*np.sin(a),r*np.cos(a),line_color='#CBD5E1',line_width=1)
        for h in range(0,24,3):
            a=h*np.pi/12;f.line([0,np.sin(a)],[0,np.cos(a)],line_color='#E2E8F0')
        a=np.arange(24)*np.pi/12
        labels=ColumnDataSource(dict(x=1.12*np.sin(a),y=1.12*np.cos(a),label=[f'{h:02d}' for h in range(24)]))
        f.add_layout(LabelSet(x='x',y='y',text='label',source=labels,text_font_size='10px',text_align='center',text_baseline='middle'))
        f.add_layout(LabelSet(x='x',y='y',text='label',source=self.rings,text_font_size='9px',text_color='#53677A',x_offset=4,background_fill_color='white',background_fill_alpha=.8))
        f.line('x','y',source=self.wheel_line,line_width=2,color='#607D94')
        dots=f.scatter('x','y',source=self.wheel,size=11,fill_color='color',fill_alpha='alpha',line_color='#334155',line_alpha='alpha',selection_line_width=3)
        f.add_tools(TapTool(renderers=[dots]),HoverTool(renderers=[dots],tooltips=[('Local hour','@hour:00'),('Mean absolute spread','@value{0.00} EUR/MWh'),('Context hours','@n'),('Hours in focus','@focus_n')]))
        self.wheel_note=note('Clockwise local hours from midnight; radius encodes mean absolute spread (EUR/MWh). Click a marker to select that hour across all dates. Grey markers are context.')
        self.tiles=ColumnDataSource(dict(day=[],month=[],value=[],date=[],n=[],focus_n=[],alpha=[],outline=[]),name='calendar_tiles')
        self.tile_mapper=LinearColorMapper(palette=list(reversed(Blues9)),low=0,high=1,nan_color='#E1E5EA')
        self.tile_plot=plot('Calendar tile map · daily mean absolute spread',height=380,x_range=[str(d) for d in range(1,32)],y_range=list(calendar.month_abbr)[1:][::-1],tools='reset,save')
        f=self.tile_plot;f.grid.visible=False;f.xaxis.axis_label='Day of month';f.xaxis.major_label_text_font_size='9px'
        r=f.rect('day','month',.94,.94,source=self.tiles,fill_color=transform('value',self.tile_mapper),fill_alpha='alpha',line_color='outline',line_width=1.5)
        f.add_tools(TapTool(renderers=[r]),HoverTool(renderers=[r],tooltips=[('Danish date','@date'),('Mean absolute spread','@value{0.00} EUR/MWh'),('Context paired hours','@n'),('Focus paired hours','@focus_n')]))
        f.add_layout(ColorBar(color_mapper=self.tile_mapper,title='EUR/MWh',width=10),'right')
        self.annual_sources=[];self.annual_plots=[];self.annual_range=Range1d(0,1)
        for y in self.years:
            ds=ColumnDataSource(dict(month=[],context=[],focus=[],n=[],focus_n=[]),name=f'months_{y}');self.annual_sources.append(ds)
            f=plot(f'{y} · monthly mean absolute spread',height=255,x_range=list(calendar.month_abbr)[1:],y_range=self.annual_range,tools='reset,save')
            f.yaxis.axis_label='EUR/MWh';f.xaxis.major_label_orientation=.9
            f.title.text_color=year_color(y);f.line('month','context',source=ds,color='#A5B4C3',line_width=2,legend_label='Context');f.line('month','focus',source=ds,color=year_color(y),line_width=2.5,legend_label='Focus')
            r=f.scatter('month','focus',source=ds,color=year_color(y),size=6)
            f.add_tools(HoverTool(renderers=[r],tooltips=[('Month','@month'),('Focus mean','@focus{0.00} EUR/MWh'),('Context mean','@context{0.00} EUR/MWh'),('Focus hours','@focus_n')]))
            f.legend.location='top_left';f.legend.label_text_font_size='9px';self.annual_plots.append(f)
        self.layout=Tabs(tabs=[TabPanel(title='Time wheel',child=column(self.wheel_plot,self.wheel_note,sizing_mode='stretch_width')),TabPanel(title='Calendar tiles',child=column(self.year,self.tile_plot,note('Each tile is one real calendar day. Blank cells are impossible dates; grey cells contain no valid observations in the current filters. Tile fill encodes spread; border identifies season (dark outline = focus). Click a populated day to explore both energy zones.'),sizing_mode='stretch_width')),TabPanel(title='Yearly small multiples',child=column(row(*self.annual_plots,sizing_mode='stretch_width'),note('Each year has its own labelled colour. All years use identical axes. Monthly values are means of hourly absolute spreads, not differences of monthly prices. Gaps indicate no selected observations.'),sizing_mode='stretch_width'))],sizing_mode='stretch_width')
    def update(self,pc,pf,active):
        c=pc.groupby('hour').abs_spread.agg(['mean','count']).reindex(range(24)); n=pf.groupby('hour').size().reindex(range(24),fill_value=0)
        v=c['mean'].to_numpy();mx=max(1,float(np.nanmax(v))) if np.isfinite(v).any() else 1
        a=np.arange(24)*np.pi/12;x=v/mx*np.sin(a);y=v/mx*np.cos(a)
        self.wheel.data=dict(x=x.tolist(),y=y.tolist(),hour=[f'{i:02d}' for i in range(24)],value=v.tolist(),n=c['count'].fillna(0).astype(int).tolist(),focus_n=n.tolist(),color=['#2166AC' if not active or k else '#A5B4C3' for k in n],alpha=[1 if not active or k else .45 for k in n])
        self.wheel_line.data=dict(x=np.r_[x,x[0]].tolist(),y=np.r_[y,y[0]].tolist())
        self.rings.data=dict(x=[0]*4,y=[.25,.5,.75,1.0],label=[f'{mx*r:.1f}' for r in [.25,.5,.75,1.0]])
        yr=int(self.year.value); self.tile_plot.title.text_color=year_color(yr); self.tile_plot.title.text=f'{yr} · Calendar tiles · daily mean absolute spread'; dates=pd.date_range(f'{yr}-01-01',f'{yr}-12-31').date
        c=pc.groupby('date').abs_spread.agg(['mean','count']).reindex(dates);n=pf.groupby('date').size().reindex(dates,fill_value=0)
        v=c['mean'].to_numpy();all_daily=pc.groupby('date').abs_spread.mean();self.tile_mapper.high=max(1,float(all_daily.max())) if len(all_daily) else 1
        self.tiles.data=dict(day=[str(d.day) for d in dates],month=[calendar.month_abbr[d.month] for d in dates],value=v.tolist(),date=[str(d) for d in dates],n=c['count'].fillna(0).astype(int).tolist(),focus_n=n.tolist(),alpha=[1 if not active or k else .3 for k in n],outline=['#172D41' if active and k else season_color(d.month) for d,k in zip(dates,n)])
        largest=1
        for y,ds in zip(self.years,self.annual_sources):
            def agg(d):
                d=d[d.year==y];return d.groupby(d.local.dt.month).abs_spread.agg(['mean','count']).reindex(range(1,13))
            c,f=agg(pc),agg(pf);vals=np.r_[c['mean'].to_numpy(),f['mean'].to_numpy()];largest=max(largest,float(np.nanmax(vals))) if np.isfinite(vals).any() else largest
            ds.data=dict(month=list(calendar.month_abbr)[1:],context=c['mean'].tolist(),focus=f['mean'].tolist(),n=c['count'].fillna(0).astype(int).tolist(),focus_n=f['count'].fillna(0).astype(int).tolist())
        self.annual_range.end=largest*1.1
