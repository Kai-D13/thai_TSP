"""
Tạo Dashboard trực quan cho phân tích Logistics
===============================================
Sử dụng dữ liệu đã geocode
"""

import pandas as pd
import numpy as np
import json

MAPBOX_API_KEY = "pk.eyJ1Ijoia2FpZHJvZ2VyIiwiYSI6ImNtY3N3eDNwaDE4a2sydm9zbm5iNzg5ajQifQ.Pb8u43XvIHre0QHGEMIbRQ"

def main():
    print("🗺️ Creating Logistics Dashboard...")
    
    # Load dữ liệu
    df = pd.read_excel("data_geocoded.xlsx")
    df_summary = pd.read_csv("customer_distance_summary.csv")
    
    # Merge để có thêm thông tin avg_distance
    df = df.merge(
        df_summary[['customer_code', 'avg_distance_km', 'min_distance_km', 'max_distance_km']], 
        left_on='to_customer_code', 
        right_on='customer_code', 
        how='left'
    )
    
    # Tính centroid
    centroid_lat = df['to_latitude'].mean()
    centroid_lon = df['to_longitude'].mean()
    
    # Phân loại theo avg_distance
    avg_threshold_high = df['avg_distance_km'].quantile(0.75)
    avg_threshold_med = df['avg_distance_km'].quantile(0.5)
    
    def categorize(row):
        if row['avg_distance_km'] >= avg_threshold_high:
            return 'far'  # Xa - nên loại bỏ
        elif row['avg_distance_km'] >= avg_threshold_med:
            return 'medium'  # Trung bình
        else:
            return 'near'  # Gần - giữ lại
    
    df['category'] = df.apply(categorize, axis=1)
    
    # Tạo GeoJSON
    features = []
    
    # Centroid
    features.append({
        "type": "Feature",
        "properties": {"type": "centroid", "name": "Tâm khu vực"},
        "geometry": {"type": "Point", "coordinates": [centroid_lon, centroid_lat]}
    })
    
    # Points
    for idx, row in df.iterrows():
        features.append({
            "type": "Feature",
            "properties": {
                "type": "delivery",
                "index": idx + 1,
                "code": str(row['to_customer_code']),
                "orders": int(row['total_order']),
                "ward": str(row['to_ward_name']),
                "district": str(row['to_district_name']),
                "tpl": str(row['tpl_name']),
                "driver": str(row['driver_name']) if pd.notna(row['driver_name']) else "N/A",
                "avg_dist": round(row['avg_distance_km'], 2),
                "min_dist": round(row['min_distance_km'], 2),
                "max_dist": round(row['max_distance_km'], 2),
                "category": row['category']
            },
            "geometry": {"type": "Point", "coordinates": [row['to_longitude'], row['to_latitude']]}
        })
    
    geojson = {"type": "FeatureCollection", "features": features}
    
    # Statistics
    far_count = (df['category'] == 'far').sum()
    medium_count = (df['category'] == 'medium').sum()
    near_count = (df['category'] == 'near').sum()
    
    # Top customers to remove
    top_far = df.nlargest(10, 'avg_distance_km')[['to_customer_code', 'to_ward_name', 'total_order', 'avg_distance_km', 'max_distance_km']].to_dict('records')
    
    html = f'''<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🚚 Logistics Dashboard - Chachoengsao</title>
    <script src='https://api.mapbox.com/mapbox-gl-js/v2.15.0/mapbox-gl.js'></script>
    <link href='https://api.mapbox.com/mapbox-gl-js/v2.15.0/mapbox-gl.css' rel='stylesheet' />
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; font-family: 'Segoe UI', sans-serif; }}
        body {{ background: #1a1a2e; color: #fff; }}
        
        .header {{
            background: linear-gradient(90deg, #16213e, #0f3460);
            padding: 15px 25px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 2px solid #00d9ff;
        }}
        
        .header h1 {{
            font-size: 1.5rem;
            background: linear-gradient(90deg, #00d9ff, #00ff88);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }}
        
        .kpi-bar {{ display: flex; gap: 15px; }}
        
        .kpi {{
            background: rgba(255,255,255,0.1);
            padding: 10px 20px;
            border-radius: 8px;
            text-align: center;
        }}
        
        .kpi-value {{ font-size: 1.5rem; font-weight: bold; }}
        .kpi-label {{ font-size: 0.75rem; color: #aaa; }}
        
        .main {{
            display: grid;
            grid-template-columns: 1fr 350px;
            height: calc(100vh - 70px);
        }}
        
        .map-container {{ position: relative; }}
        #map {{ width: 100%; height: 100%; }}
        
        .controls {{
            position: absolute;
            top: 15px;
            left: 15px;
            z-index: 1000;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        
        .btn {{
            background: rgba(26,26,46,0.95);
            border: 1px solid rgba(0,217,255,0.3);
            color: #fff;
            padding: 10px 15px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.85rem;
            transition: all 0.3s;
        }}
        
        .btn:hover, .btn.active {{
            background: rgba(0,217,255,0.2);
            border-color: #00d9ff;
        }}
        
        .sidebar {{
            background: #16213e;
            padding: 15px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 15px;
        }}
        
        .card {{
            background: rgba(255,255,255,0.05);
            border-radius: 10px;
            padding: 15px;
        }}
        
        .card h3 {{
            color: #00d9ff;
            font-size: 0.95rem;
            margin-bottom: 12px;
        }}
        
        .stats {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }}
        
        .stat {{
            text-align: center;
            padding: 10px;
            background: rgba(0,0,0,0.2);
            border-radius: 8px;
        }}
        
        .stat-val {{ font-size: 1.3rem; font-weight: bold; }}
        .stat-lbl {{ font-size: 0.7rem; color: #888; }}
        
        .list {{ max-height: 300px; overflow-y: auto; }}
        
        .item {{
            display: flex;
            justify-content: space-between;
            padding: 10px;
            margin: 5px 0;
            background: rgba(0,0,0,0.2);
            border-radius: 8px;
            cursor: pointer;
            transition: all 0.2s;
            border-left: 4px solid;
        }}
        
        .item:hover {{ background: rgba(255,255,255,0.1); }}
        .item.far {{ border-color: #ff4757; }}
        .item.medium {{ border-color: #ffa502; }}
        .item.near {{ border-color: #2ed573; }}
        
        .item-info {{ flex: 1; }}
        .item-code {{ font-weight: bold; }}
        .item-ward {{ font-size: 0.75rem; color: #888; }}
        .item-dist {{ font-size: 0.7rem; color: #666; margin-top: 3px; }}
        
        .legend {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 8px;
        }}
        
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 0.8rem;
            padding: 8px;
            background: rgba(0,0,0,0.2);
            border-radius: 5px;
        }}
        
        .dot {{ width: 12px; height: 12px; border-radius: 50%; }}
        
        .mapboxgl-popup-content {{
            background: rgba(26,26,46,0.98) !important;
            color: #fff !important;
            border-radius: 10px !important;
            padding: 0 !important;
            border: 1px solid rgba(0,217,255,0.3) !important;
            min-width: 250px;
        }}
        
        .popup-header {{
            background: linear-gradient(90deg, #0f3460, #533483);
            padding: 10px 15px;
        }}
        
        .popup-title {{ font-weight: bold; }}
        .popup-sub {{ font-size: 0.75rem; color: #aaa; }}
        
        .popup-body {{ padding: 10px 15px; }}
        
        .popup-row {{
            display: flex;
            justify-content: space-between;
            padding: 5px 0;
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }}
        
        .popup-label {{ color: #888; font-size: 0.8rem; }}
        .popup-value {{ font-weight: 500; }}
        
        .popup-badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 15px;
            font-size: 0.75rem;
            margin-top: 10px;
        }}
        
        .badge-far {{ background: #ff4757; }}
        .badge-medium {{ background: #ffa502; color: #000; }}
        .badge-near {{ background: #2ed573; color: #000; }}
        
        .mapboxgl-popup-close-button {{ color: #fff !important; font-size: 18px !important; }}
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>🚚 Logistics Optimization Dashboard</h1>
            <div style="color: #888; font-size: 0.8rem;">Chachoengsao Province • 36 điểm giao hàng</div>
        </div>
        <div class="kpi-bar">
            <div class="kpi">
                <div class="kpi-value" style="color: #00d9ff;">36</div>
                <div class="kpi-label">Tổng điểm</div>
            </div>
            <div class="kpi">
                <div class="kpi-value" style="color: #ff4757;">{far_count}</div>
                <div class="kpi-label">Xa (Nên bỏ)</div>
            </div>
            <div class="kpi">
                <div class="kpi-value" style="color: #ffa502;">{medium_count}</div>
                <div class="kpi-label">Trung bình</div>
            </div>
            <div class="kpi">
                <div class="kpi-value" style="color: #2ed573;">{near_count}</div>
                <div class="kpi-label">Gần (Giữ)</div>
            </div>
        </div>
    </div>
    
    <div class="main">
        <div class="map-container">
            <div id="map"></div>
            <div class="controls">
                <button class="btn active" onclick="showAll()">🗺️ Tất cả</button>
                <button class="btn" onclick="showFar()">🔴 Điểm xa</button>
                <button class="btn" onclick="showNear()">🟢 Điểm gần</button>
                <button class="btn" onclick="toggleHeatmap()">🔥 Heatmap</button>
                <button class="btn" onclick="fitBounds()">🎯 Fit bounds</button>
            </div>
        </div>
        
        <div class="sidebar">
            <div class="card">
                <h3>📊 Phân bố khoảng cách</h3>
                <div class="stats">
                    <div class="stat">
                        <div class="stat-val" style="color: #ff4757;">{far_count}</div>
                        <div class="stat-lbl">Xa (>{avg_threshold_high:.1f}km)</div>
                    </div>
                    <div class="stat">
                        <div class="stat-val" style="color: #ffa502;">{medium_count}</div>
                        <div class="stat-lbl">TB ({avg_threshold_med:.1f}-{avg_threshold_high:.1f}km)</div>
                    </div>
                    <div class="stat">
                        <div class="stat-val" style="color: #2ed573;">{near_count}</div>
                        <div class="stat-lbl">Gần (<{avg_threshold_med:.1f}km)</div>
                    </div>
                </div>
            </div>
            
            <div class="card">
                <h3>🔍 Chú thích</h3>
                <div class="legend">
                    <div class="legend-item">
                        <div class="dot" style="background: #ff4757;"></div>
                        <span>Xa - Nên loại bỏ</span>
                    </div>
                    <div class="legend-item">
                        <div class="dot" style="background: #ffa502;"></div>
                        <span>Trung bình</span>
                    </div>
                    <div class="legend-item">
                        <div class="dot" style="background: #2ed573;"></div>
                        <span>Gần - Giữ lại</span>
                    </div>
                    <div class="legend-item">
                        <div class="dot" style="background: #00d9ff;"></div>
                        <span>Tâm khu vực</span>
                    </div>
                </div>
            </div>
            
            <div class="card" style="flex: 1;">
                <h3>🔴 Top 10 điểm xa nhất (Nên loại bỏ)</h3>
                <div class="list">
                    {"".join([f'''
                    <div class="item far" onclick="flyTo({p['to_customer_code']})">
                        <div class="item-info">
                            <div class="item-code">Điểm {i+1} - KH {p['to_customer_code']}</div>
                            <div class="item-ward">{p['to_ward_name']}</div>
                            <div class="item-dist">TB: {p['avg_distance_km']:.1f}km | Max: {p['max_distance_km']:.1f}km | Đơn: {p['total_order']}</div>
                        </div>
                    </div>
                    ''' for i, p in enumerate(top_far)])}
                </div>
            </div>
        </div>
    </div>
    
    <script>
        mapboxgl.accessToken = '{MAPBOX_API_KEY}';
        
        const geojson = {json.dumps(geojson)};
        const centroid = [{centroid_lon}, {centroid_lat}];
        
        // Lookup table
        const pointLookup = {{}};
        geojson.features.forEach(f => {{
            if (f.properties.type === 'delivery') {{
                pointLookup[f.properties.code] = f.geometry.coordinates;
            }}
        }});
        
        const map = new mapboxgl.Map({{
            container: 'map',
            style: 'mapbox://styles/mapbox/dark-v11',
            center: centroid,
            zoom: 10
        }});
        
        map.addControl(new mapboxgl.NavigationControl());
        
        let heatmapOn = false;
        
        map.on('load', () => {{
            map.addSource('points', {{ type: 'geojson', data: geojson }});
            
            // Heatmap
            map.addLayer({{
                id: 'heatmap',
                type: 'heatmap',
                source: 'points',
                filter: ['==', ['get', 'type'], 'delivery'],
                layout: {{ visibility: 'none' }},
                paint: {{
                    'heatmap-weight': ['interpolate', ['linear'], ['get', 'orders'], 0, 0, 500, 1],
                    'heatmap-intensity': 1.5,
                    'heatmap-radius': 35,
                    'heatmap-opacity': 0.7,
                    'heatmap-color': [
                        'interpolate', ['linear'], ['heatmap-density'],
                        0, 'transparent',
                        0.2, '#00d9ff',
                        0.4, '#00ff88',
                        0.6, '#ffd93d',
                        0.8, '#ffa502',
                        1, '#ff4757'
                    ]
                }}
            }});
            
            // Far points (red)
            map.addLayer({{
                id: 'points-far',
                type: 'circle',
                source: 'points',
                filter: ['all', ['==', ['get', 'type'], 'delivery'], ['==', ['get', 'category'], 'far']],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'orders'], 0, 8, 500, 22],
                    'circle-color': '#ff4757',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2
                }}
            }});
            
            // Medium points (orange)
            map.addLayer({{
                id: 'points-medium',
                type: 'circle',
                source: 'points',
                filter: ['all', ['==', ['get', 'type'], 'delivery'], ['==', ['get', 'category'], 'medium']],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'orders'], 0, 8, 500, 22],
                    'circle-color': '#ffa502',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2
                }}
            }});
            
            // Near points (green)
            map.addLayer({{
                id: 'points-near',
                type: 'circle',
                source: 'points',
                filter: ['all', ['==', ['get', 'type'], 'delivery'], ['==', ['get', 'category'], 'near']],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'orders'], 0, 8, 500, 22],
                    'circle-color': '#2ed573',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2
                }}
            }});
            
            // Centroid
            map.addLayer({{
                id: 'centroid',
                type: 'circle',
                source: 'points',
                filter: ['==', ['get', 'type'], 'centroid'],
                paint: {{
                    'circle-radius': 12,
                    'circle-color': '#00d9ff',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 3
                }}
            }});
            
            // Labels
            map.addLayer({{
                id: 'labels',
                type: 'symbol',
                source: 'points',
                filter: ['==', ['get', 'type'], 'delivery'],
                layout: {{
                    'text-field': ['concat', 'Đ', ['get', 'index']],
                    'text-size': 10,
                    'text-offset': [0, 1.5]
                }},
                paint: {{
                    'text-color': '#fff',
                    'text-halo-color': '#000',
                    'text-halo-width': 1
                }}
            }});
            
            // Click handlers
            ['points-far', 'points-medium', 'points-near', 'centroid'].forEach(layer => {{
                map.on('click', layer, (e) => {{
                    const p = e.features[0].properties;
                    const coords = e.features[0].geometry.coordinates;
                    
                    let html = '';
                    if (p.type === 'centroid') {{
                        html = '<div class="popup-header"><div class="popup-title">📍 Tâm khu vực</div></div><div class="popup-body">Trung tâm của 36 điểm giao hàng</div>';
                    }} else {{
                        const badgeClass = p.category === 'far' ? 'badge-far' : p.category === 'medium' ? 'badge-medium' : 'badge-near';
                        const status = p.category === 'far' ? 'Xa - Nên loại bỏ' : p.category === 'medium' ? 'Trung bình' : 'Gần - Giữ lại';
                        
                        html = `
                            <div class="popup-header">
                                <div class="popup-title">📦 Điểm ${{p.index}} - KH: ${{p.code}}</div>
                                <div class="popup-sub">${{p.ward}} • ${{p.district}}</div>
                            </div>
                            <div class="popup-body">
                                <div class="popup-row"><span class="popup-label">Số đơn hàng</span><span class="popup-value">${{p.orders}}</span></div>
                                <div class="popup-row"><span class="popup-label">3PL</span><span class="popup-value">${{p.tpl}}</span></div>
                                <div class="popup-row"><span class="popup-label">Tài xế</span><span class="popup-value">${{p.driver}}</span></div>
                                <div class="popup-row"><span class="popup-label">TB khoảng cách</span><span class="popup-value" style="color:#00d9ff;">${{p.avg_dist}} km</span></div>
                                <div class="popup-row"><span class="popup-label">Gần nhất</span><span class="popup-value">${{p.min_dist}} km</span></div>
                                <div class="popup-row"><span class="popup-label">Xa nhất</span><span class="popup-value">${{p.max_dist}} km</span></div>
                                <div style="text-align:center;"><span class="popup-badge ${{badgeClass}}">${{status}}</span></div>
                            </div>
                        `;
                    }}
                    
                    new mapboxgl.Popup().setLngLat(coords).setHTML(html).addTo(map);
                }});
                
                map.on('mouseenter', layer, () => {{ map.getCanvas().style.cursor = 'pointer'; }});
                map.on('mouseleave', layer, () => {{ map.getCanvas().style.cursor = ''; }});
            }});
        }});
        
        function showAll() {{
            ['points-far', 'points-medium', 'points-near'].forEach(l => map.setLayoutProperty(l, 'visibility', 'visible'));
            document.querySelectorAll('.btn').forEach(b => b.classList.remove('active'));
            event.target.classList.add('active');
        }}
        
        function showFar() {{
            map.setLayoutProperty('points-far', 'visibility', 'visible');
            map.setLayoutProperty('points-medium', 'visibility', 'none');
            map.setLayoutProperty('points-near', 'visibility', 'none');
            document.querySelectorAll('.btn').forEach(b => b.classList.remove('active'));
            event.target.classList.add('active');
        }}
        
        function showNear() {{
            map.setLayoutProperty('points-far', 'visibility', 'none');
            map.setLayoutProperty('points-medium', 'visibility', 'none');
            map.setLayoutProperty('points-near', 'visibility', 'visible');
            document.querySelectorAll('.btn').forEach(b => b.classList.remove('active'));
            event.target.classList.add('active');
        }}
        
        function toggleHeatmap() {{
            heatmapOn = !heatmapOn;
            map.setLayoutProperty('heatmap', 'visibility', heatmapOn ? 'visible' : 'none');
            event.target.classList.toggle('active', heatmapOn);
        }}
        
        function fitBounds() {{
            const bounds = new mapboxgl.LngLatBounds();
            geojson.features.forEach(f => bounds.extend(f.geometry.coordinates));
            map.fitBounds(bounds, {{ padding: 50 }});
        }}
        
        function flyTo(code) {{
            const coords = pointLookup[code.toString()];
            if (coords) {{
                map.flyTo({{ center: coords, zoom: 14, duration: 1500 }});
            }}
        }}
    </script>
</body>
</html>'''
    
    with open("logistics_dashboard.html", "w", encoding="utf-8") as f:
        f.write(html)
    
    print(f"✅ Saved: logistics_dashboard.html")
    print(f"\n📊 Summary:")
    print(f"   - Far (should remove): {far_count}")
    print(f"   - Medium: {medium_count}")
    print(f"   - Near (keep): {near_count}")

if __name__ == "__main__":
    main()
