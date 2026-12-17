"""EnerScope: data abstraction and transformations (no UI dependencies)."""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
ZONE = ['DK1','DK2']
SOURCE = ['total_wind','solar','thermal_generation','hydro_power']
LABEL = dict(zip(SOURCE,['Wind','Solar','Thermal','Hydro']))
COLORS = dict(zip(SOURCE,['#00866B','#D6A400','#64748B','#8B5AA5']))
ZONE_COLORS = {'DK1':'#2166AC','DK2':'#B35806'}
SEASONS = ['Winter','Spring','Summer','Autumn']
# Stable semantic keys: independent of date/season filters.
SEASON_COLORS = {'Winter':'#56B4E9','Spring':'#4D9221','Summer':'#E6AB02','Autumn':'#B23A48'}
YEAR_COLORS = {2022:'#6A3D9A',2023:'#007F82',2024:'#C44E99'}
MONTH_SEASON = {12:'Winter',1:'Winter',2:'Winter',3:'Spring',4:'Spring',5:'Spring',6:'Summer',7:'Summer',8:'Summer',9:'Autumn',10:'Autumn',11:'Autumn'}
def year_color(year):
    return YEAR_COLORS.get(int(year), '#53677A')
def season_color(month):
    return SEASON_COLORS[MONTH_SEASON[int(month)]]
WEEKDAYS = ['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday']
CATEGORIES = ['Low','Moderate','High']
TZ = 'Europe/Copenhagen'

def temporal(df):
    df = df.copy()
    df['timestamp_utc'] = pd.to_datetime(df.timestamp_utc, utc=True, errors='raise')
    if df.timestamp_utc.isna().any(): raise ValueError('Missing UTC timestamp')
    local = df.timestamp_utc.dt.tz_convert(TZ)
    df['local'] = local
    df['date'] = local.dt.date
    df['hour'] = local.dt.hour
    df['weekday'] = local.dt.day_name()
    df['year'] = local.dt.year
    df['season'] = local.dt.month.map(MONTH_SEASON)
    return df

def load_data(root=ROOT/'data'/'processed'):
    e = pd.read_csv(Path(root)/'energy_features.csv', usecols=['timestamp_utc','price_area','price_eur','consumption']+SOURCE)
    p = pd.read_csv(Path(root)/'rq1_price_spread_features.csv', usecols=['timestamp_utc','price_dk1','price_dk2'])
    e,p=temporal(e),temporal(p)
    for df,cols in [(e,['price_eur','consumption']+SOURCE),(p,['price_dk1','price_dk2'])]:
        for c in cols: df[c]=pd.to_numeric(df[c],errors='raise').replace([np.inf,-np.inf],np.nan)
    if e.duplicated(['timestamp_utc','price_area']).any() or p.timestamp_utc.duplicated().any(): raise ValueError('Duplicate hourly keys')
    if set(e.price_area)!=set(ZONE): raise ValueError('Expected DK1 and DK2')
    e=e.sort_values(['timestamp_utc','price_area']).reset_index(drop=True)
    p=p.sort_values('timestamp_utc').reset_index(drop=True)
    wide=e.pivot(index='timestamp_utc',columns='price_area',values='price_eur').reindex(columns=ZONE)
    if not wide.index.equals(pd.DatetimeIndex(p.timestamp_utc)) or not np.allclose(wide.values,p[['price_dk1','price_dk2']].values,equal_nan=True): raise ValueError('Price tables disagree')
    p['spread']=p.price_dk1-p.price_dk2; p['abs_spread']=p.spread.abs()
    e['valid_mix']=e[SOURCE].notna().all(axis=1)&e[SOURCE].ge(0).all(axis=1)
    e['valid_demand']=e.valid_mix&e.consumption.gt(0)
    return e,p

def context(df,start,end,seasons):
    # Inclusive local calendar dates; UTC keys remain unique over DST.
    return df.loc[df.date.between(start,end)&df.season.isin(seasons)]

def focused(p,e,selection):
    if not selection: return p,e
    if selection['kind']=='interval':
        a,b=pd.Timestamp(selection['start']),pd.Timestamp(selection['end'])
        return p[p.timestamp_utc.between(a,b,inclusive='left')],e[e.timestamp_utc.between(a,b,inclusive='left')]
    if selection['kind']=='cycle':
        return p[(p.weekday==selection['weekday'])&(p.hour==selection['hour'])],e[(e.weekday==selection['weekday'])&(e.hour==selection['hour'])]
    if selection['kind']=='hour': return p[p.hour==selection['hour']],e[e.hour==selection['hour']]
    if selection['kind']=='season': return p[p.season==selection['season']],e[e.season==selection['season']]
    return p,e

def categories(e,low,high):
    if not np.isfinite([low,high]).all() or low>=high: raise ValueError('Lower threshold must be less than upper threshold.')
    e=e.copy();e['category']=pd.cut(e.price_eur,[-np.inf,low,high,np.inf],labels=CATEGORIES)
    return e

def grouped_mix(e,by):
    v=e[e.valid_mix].copy()
    g=v.groupby(by,observed=True)[SOURCE].sum(min_count=1)
    n=v.groupby(by,observed=True).size().rename('n')
    total=g.sum(axis=1,min_count=len(SOURCE)).replace(0,np.nan)
    return g.div(total,axis=0).mul(100).join(n)

def grouped_demand(e,by):
    v=e[e.valid_demand];g=v.groupby(by,observed=True)[SOURCE+['consumption']].sum(min_count=1)
    n=v.groupby(by,observed=True).size().rename('n')
    r=g[SOURCE].div(g.consumption,axis=0).mul(100)
    r['total']=r.sum(axis=1,min_count=len(SOURCE));return r.join(n)

def bin_keys(df,res):
    t=df.local
    if res=='Hourly': return df.timestamp_utc
    # Local midnight boundaries; convert to UTC for browser axis and exact intervals.
    if res=='Daily': k=t.dt.normalize()
    elif res=='Weekly': k=(t.dt.tz_localize(None).dt.normalize()-pd.to_timedelta(t.dt.dayofweek,unit='D')).dt.tz_localize(TZ)
    elif res=='Monthly': k=t.dt.tz_localize(None).dt.to_period('M').dt.to_timestamp().dt.tz_localize(TZ)
    else: raise ValueError(res)
    return k.dt.tz_convert('UTC')

def bin_end(t,res):
    t=pd.DatetimeIndex(t)
    if res=='Hourly':return t+pd.Timedelta(hours=1)
    local=t.tz_convert(TZ).tz_localize(None)
    delta={'Daily':pd.DateOffset(days=1),'Weekly':pd.DateOffset(days=7),'Monthly':pd.DateOffset(months=1)}[res]
    return (local+delta).tz_localize(TZ).tz_convert('UTC')

def binned(df,res,cols,how='mean'):
    if df.empty: return pd.DataFrame(columns=['bin','end','label','n']+cols)
    f=df.assign(bin=bin_keys(df,res));g=f.groupby('bin',sort=True)
    out=(g[cols].mean() if how=='mean' else g[cols].sum(min_count=1)).join(g.size().rename('n')).reset_index()
    out['end']=bin_end(out.bin,res)
    out['label']=out.bin.dt.tz_convert(TZ).dt.strftime('%Y-%m-%d %H:%M %Z')
    return out

def split_runs(df):
    if df.empty:return []
    starts=df.bin.ne(df.end.shift()).cumsum()
    return [g for _,g in df.groupby(starts)]

def price_grid(p,metric):
    if p.empty: return pd.DataFrame(np.nan,index=WEEKDAYS,columns=range(24))
    return p.pivot_table(index='weekday',columns='hour',values=metric,aggfunc='mean').reindex(index=WEEKDAYS,columns=range(24))
