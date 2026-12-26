import json, pathlib, numpy as np, pandas as pd, plotly.express as px, plotly.graph_objects as go, streamlit as st
from scipy import stats
ROOT=pathlib.Path(__file__).resolve().parents[1]
st.set_page_config(page_title='NYC 311 Response Equity',layout='wide')
C=['#0072B2','#E69F00','#009E73','#D55E00','#CC79A7']
B=['Bronx','Brooklyn','Manhattan','Queens','Staten Island']; CM=dict(zip(B,C))

@st.cache_data
def load():
    return (pd.read_csv(ROOT/'data/cleaned_311_sample.csv'),
            json.load(open(ROOT/'data/nyc_community_districts.geojson')),
            pd.read_csv(ROOT/'docs/gap_by_year.csv'),
            pd.read_csv(ROOT/'docs/model_importance.csv',index_col=0))
d,geo,gap,imp=load()

st.sidebar.header('Filters')
years=st.sidebar.slider('Year opened',2010,2019,(2015,2019))
def pick(label,col):
    return st.sidebar.multiselect(label,sorted(d[col].dropna().unique()),help='Empty = all')
sel={'borough':pick('Borough','borough'),'complaint_type':pick('Complaint type','complaint_type'),
     'agency':pick('Agency','agency'),'channel':pick('Channel','channel')}
base=d
for k,v in sel.items():
    if v: base=base[base[k].isin(v)]
f=base[base.year.between(*years)]
n_years=years[1]-years[0]+1
prev=base[base.year.between(years[0]-n_years,years[0]-1)]
if f.empty: st.warning('No requests match these filters.'); st.stop()

def metrics(x):
    if x.empty: return [np.nan]*5
    r=x[x.borough!='Unspecified'].groupby('borough').closed_in_7d.agg(['mean','size']).query('size>=30')['mean']
    return [len(x),x.response_days.median(),x.closed_in_7d.mean()*100,x.closed.isna().mean()*100,
            (r.max()-r.min())*100 if len(r)>1 else np.nan]

page=st.radio('View',['Executive overview','Analytical exploration','Geography and detail'],horizontal=True)
st.caption('Sample of 42 requests per month. Use it to compare speed, not to count request volume.')

if page=='Executive overview':
    st.title('Are some New Yorkers waiting longer?')
    st.info('Complaint type and agency drive delay far more than borough does. Target the slow case types first. Evidence that the borough gap is growing is weak.')
    now,old=metrics(f),metrics(prev)
    names=['Rows in sample','Median response (days)','Closed in 7 days (%)','No valid close date (%)','Borough gap (points)']
    for i,(col,name) in enumerate(zip(st.columns(5),names)):
        delta=None if np.isnan(old[i]) or np.isnan(now[i]) else f'{now[i]-old[i]:+.1f} vs previous'
        col.metric(name,'n/a' if np.isnan(now[i]) else f'{now[i]:,.0f}' if i==0 else f'{now[i]:.1f}',delta,
                   delta_color='off' if i==0 else 'normal' if i==2 else 'inverse')
    st.caption(f'7-day target: 75% (project benchmark, not a city standard). Current: {now[2]:.1f}%. Previous = the {n_years} years before the selection, where available.')
    a,b=st.columns(2)
    g=f[f.borough.isin(B)].groupby('borough').response_days.median().sort_values().reset_index()
    fig=px.bar(g,x='response_days',y='borough',color='borough',color_discrete_map=CM,title='Median days by borough (click a bar)')
    ev=a.plotly_chart(fig.update_layout(showlegend=False),on_select='rerun',key='bar')
    chosen=[p['y'] for p in ev.selection.points] if ev and ev.selection.points else []
    a.caption('Clicking a bar filters only the complaint chart beside it. Double-click to reset.')
    link=f[f.borough.isin(chosen)] if chosen else f
    t=link.groupby('complaint_type').agg(n=('request_id','size'),days=('response_days','median')).query('n>=10').nlargest(10,'days').reset_index()
    b.plotly_chart(px.bar(t.sort_values('days'),x='days',y='complaint_type',title='Slowest complaint types: '+(', '.join(chosen) or 'all shown boroughs'),color_discrete_sequence=C))
    y=base.groupby(['year','month']).closed_in_7d.mean().mul(100).reset_index()
    y['date']=pd.to_datetime(y[['year','month']].assign(day=1))
    fig=go.Figure([go.Scatter(x=y.date,y=y.closed_in_7d,name='Monthly',line=dict(color='#999999',width=1)),
                   go.Scatter(x=y.date,y=y.closed_in_7d.rolling(12,min_periods=6).mean(),name='12-month trend',line=dict(color=C[0],width=3))])
    fig.add_vrect(x0=f'{years[0]}-01-01',x1=f'{years[1]}-12-31',opacity=.08,line_width=0)
    st.plotly_chart(fig.update_layout(title='Closed within 7 days (%), selected period shaded',yaxis_range=[0,100]))

elif page=='Analytical exploration':
    st.title('What explains slow response?')
    h=f[f.borough.isin(B)]
    top=h.complaint_type.value_counts().head(12).index
    p=h[h.complaint_type.isin(top)].pivot_table(index='complaint_type',columns='borough',values='closed_in_7d')*100
    st.plotly_chart(px.imshow(p,text_auto='.0f',color_continuous_scale='Viridis',aspect='auto',title='Closed in 7 days (%), top complaints by borough (small cells are noisy)'))
    st.subheader('Is the borough gap growing?')
    st.warning('This chart always uses all data. Sidebar filters do not change it.')
    kind=st.radio('Measure',['raw','adjusted'],horizontal=True,format_func={'raw':'Raw (as recorded)','adjusted':'Adjusted (same complaint mix for every borough)'}.get)
    fig=go.Figure([go.Scatter(x=gap.year,y=gap[f'{s}_{kind}_gap'],name=n,line=dict(color=c)) for s,n,c in [('sample','5,040 sample',C[1]),('full','100,355-row file',C[0])]])
    st.plotly_chart(fig.update_layout(yaxis_title='Gap (percentage points)',yaxis_rangemode='tozero'))
    st.caption('The sample is noisy; trust the full-file line.')
    st.subheader('Trend and 3-year projection of 7-day closure')
    y=base.groupby('year').closed_in_7d.mean().mul(100)
    if len(y)>2:
        x=y.index.values.astype(float); m=stats.linregress(x,y.values); fx=np.arange(2010,2023)
        fit=m.intercept+m.slope*fx; res=y.values-(m.intercept+m.slope*x); n=len(x)
        band=stats.t.ppf(.975,n-2)*np.sqrt((res**2).sum()/(n-2))*np.sqrt(1+1/n+(fx-x.mean())**2/((x-x.mean())**2).sum())
        fig=go.Figure([go.Scatter(x=fx,y=np.clip(fit+band,0,100),line=dict(width=0),showlegend=False),
            go.Scatter(x=fx,y=np.clip(fit-band,0,100),fill='tonexty',line=dict(width=0),name='95% prediction band'),
            go.Scatter(x=fx,y=fit,name='Linear fit',line=dict(dash='dash',color=C[0])),
            go.Scatter(x=x,y=y.values,name='Observed',mode='markers',marker=dict(color=C[3],size=9))])
        st.plotly_chart(fig); st.caption(f'Slope {m.slope:+.2f} points per year (p = {m.pvalue:.2f}). A linear projection is illustrative only.')
    st.subheader('Explainable model: what predicts missing the 7-day mark?')
    imp.columns=['AUC drop']
    st.plotly_chart(px.bar(imp.sort_values('AUC drop'),x='AUC drop',orientation='h',color_discrete_sequence=C))
    st.caption('Random forest, trained 2010-2017, tested 2018-2019. Agency and complaint type overlap. Importance is not causation.')

else:
    st.title('Where are the slow cases?')
    v=f.dropna(subset=['district']).groupby('district').agg(days=('response_days','median'),rate=('closed_in_7d','mean'),n=('request_id','size')).reset_index()
    v['id']=v.district.astype(int)
    fig=px.choropleth(v,geojson=geo,locations='id',featureidkey='properties.GEOCODE',color='days',color_continuous_scale='Viridis_r',hover_data=['n','rate'],title='Median response days by community district')
    fig.update_geos(fitbounds='locations',visible=False); st.plotly_chart(fig.update_layout(height=550))
    st.subheader('Drill down: borough, then district, then complaint (click a box)')
    h=f[f.borough.isin(B)].copy(); h['district_name']=h.district.map(lambda x:'Unknown' if pd.isna(x) else f'District {int(x)%100}')
    st.plotly_chart(px.treemap(h,path=['borough','district_name','complaint_type'],color='borough',color_discrete_map=CM))
    a,b=st.columns(2); bo=a.selectbox('Borough detail',sorted(h.borough.unique()))
    q=h[h.borough==bo]; dn=b.selectbox('District',sorted(q.district_name.unique())); q=q[q.district_name==dn]
    st.dataframe(q[['created','closed','complaint_type','descriptor','agency','status','response_days']].sort_values('response_days',ascending=False),hide_index=True)
    st.subheader('Share of requests against share of population (selected years)')
    pop=h.groupby('borough').population.mean(); s=pd.DataFrame({'Requests %':h.borough.value_counts(normalize=True)*100,'Population %':pop/pop.sum()*100}).reset_index()
    st.plotly_chart(px.bar(s,x='borough',y=['Requests %','Population %'],barmode='group',color_discrete_sequence=C))
    st.download_button('Download filtered rows',f.to_csv(index=False),'filtered.csv')
