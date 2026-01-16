"""
Advanced Logistics Analysis with Multiple DBSCAN Parameters
============================================================
Phân tích với nhiều giá trị eps khác nhau để tìm outlier tối ưu
"""

import pandas as pd
import numpy as np
from sklearn.cluster import DBSCAN
from scipy.spatial import ConvexHull
import json

MAPBOX_API_KEY = "pk.eyJ1Ijoia2FpZHJvZ2VyIiwiYSI6ImNtY3N3eDNwaDE4a2sydm9zbm5iNzg5ajQifQ.Pb8u43XvIHre0QHGEMIbRQ"

def load_data():
    df = pd.read_excel("data_thai_land.xlsx")
    return df

def haversine(lat1, lon1, lat2, lon2):
    """Tính khoảng cách Haversine giữa 2 điểm (km)"""
    R = 6371
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
    c = 2 * np.arcsin(np.sqrt(a))
    return R * c

def calculate_all_metrics(df):
    """Tính tất cả các metrics cho phân tích"""
    
    # 1. Centroid
    centroid_lat = df['to_latitude'].mean()
    centroid_lon = df['to_longitude'].mean()
    
    # 2. Khoảng cách từ centroid
    df['dist_from_center'] = df.apply(
        lambda row: haversine(centroid_lat, centroid_lon, row['to_latitude'], row['to_longitude']), 
        axis=1
    )
    
    # 3. Distance Matrix
    n = len(df)
    coords = df[['to_latitude', 'to_longitude']].values
    dist_matrix = np.zeros((n, n))
    for i in range(n):
        for j in range(n):
            if i != j:
                dist_matrix[i, j] = haversine(coords[i][0], coords[i][1], coords[j][0], coords[j][1])
    
    # 4. Nearest Neighbor Distance (khoảng cách đến điểm gần nhất)
    df['nearest_neighbor_dist'] = [
        np.min(dist_matrix[i][dist_matrix[i] > 0]) if np.any(dist_matrix[i] > 0) else 0 
        for i in range(n)
    ]
    
    # 5. Average distance to all other points
    df['avg_dist_to_others'] = [np.mean(dist_matrix[i][dist_matrix[i] > 0]) for i in range(n)]
    
    # 6. DBSCAN với eps=3km (chặt hơn)
    eps_strict = 3.0 / 111.0
    dbscan_strict = DBSCAN(eps=eps_strict, min_samples=2, metric='haversine')
    coords_rad = np.radians(coords)
    df['cluster_strict'] = dbscan_strict.fit_predict(coords_rad)
    df['is_outlier_strict'] = df['cluster_strict'] == -1
    
    # 7. DBSCAN với eps=4km (trung bình)
    eps_medium = 4.0 / 111.0
    dbscan_medium = DBSCAN(eps=eps_medium, min_samples=2, metric='haversine')
    df['cluster_medium'] = dbscan_medium.fit_predict(coords_rad)
    df['is_outlier_medium'] = df['cluster_medium'] == -1
    
    # 8. DBSCAN với eps=5km (lỏng)
    eps_loose = 5.0 / 111.0
    dbscan_loose = DBSCAN(eps=eps_loose, min_samples=3, metric='haversine')
    df['cluster_loose'] = dbscan_loose.fit_predict(coords_rad)
    df['is_outlier_loose'] = df['cluster_loose'] == -1
    
    # 9. TSP Marginal Cost
    def nearest_neighbor_tsp(dist_mat, excluded=None):
        valid = [i for i in range(len(dist_mat)) if i != excluded]
        if len(valid) < 2:
            return 0
        current = valid[0]
        visited = {current}
        total = 0
        while len(visited) < len(valid):
            min_d = float('inf')
            next_p = None
            for j in valid:
                if j not in visited and dist_mat[current][j] < min_d:
                    min_d = dist_mat[current][j]
                    next_p = j
            if next_p is not None:
                total += min_d
                visited.add(next_p)
                current = next_p
        total += dist_mat[current][valid[0]]
        return total
    
    total_tsp = nearest_neighbor_tsp(dist_matrix)
    df['marginal_cost'] = [total_tsp - nearest_neighbor_tsp(dist_matrix, i) for i in range(n)]
    
    # 10. Convex Hull
    try:
        hull = ConvexHull(coords)
        df['is_boundary'] = False
        df.iloc[hull.vertices, df.columns.get_loc('is_boundary')] = True
    except:
        df['is_boundary'] = False
    
    # 11. Calculate comprehensive score
    def normalize(s):
        if s.max() - s.min() == 0:
            return s * 0
        return (s - s.min()) / (s.max() - s.min())
    
    # Điểm composite
    score = (
        normalize(df['dist_from_center']) * 25 +  # Xa trung tâm
        normalize(df['nearest_neighbor_dist']) * 20 +  # Xa điểm gần nhất
        normalize(df['avg_dist_to_others']) * 15 +  # Xa tất cả điểm khác
        df['is_outlier_strict'].astype(int) * 25 +  # Outlier (eps=3km)
        df['is_outlier_medium'].astype(int) * 10 +  # Outlier (eps=4km)
        normalize(df['marginal_cost']) * 15  # Chi phí biên cao
    )
    
    # Giảm điểm nếu có nhiều đơn hàng (giữ lại khách hàng lớn)
    order_weight = normalize(df['total_order']) * -10
    score = score + order_weight
    
    df['composite_score'] = score
    
    # Recommendation
    def categorize(row):
        s = row['composite_score']
        if s >= 50:
            return 'Nên loại bỏ'
        elif s >= 35:
            return 'Cần xem xét'
        elif s >= 25:
            return 'Có thể cân nhắc'
        else:
            return 'Giữ lại'
    
    df['recommendation'] = df.apply(categorize, axis=1)
    
    # Priority level
    df['priority'] = df['composite_score'].rank(ascending=False).astype(int)
    
    return df, (centroid_lat, centroid_lon), total_tsp

def generate_advanced_dashboard(df, centroid, total_tsp):
    """Tạo dashboard HTML nâng cao với nhiều tính năng"""
    
    # Prepare GeoJSON
    features = []
    
    # Centroid
    features.append({
        "type": "Feature",
        "properties": {"type": "centroid", "name": "Tâm khu vực"},
        "geometry": {"type": "Point", "coordinates": [centroid[1], centroid[0]]}
    })
    
    # Points
    for idx, row in df.iterrows():
        features.append({
            "type": "Feature",
            "properties": {
                "type": "delivery",
                "code": str(row['to_customer_code']),
                "orders": int(row['total_order']),
                "ward": str(row['to_ward_name']),
                "district": str(row['to_district_name']),
                "tpl": str(row['tpl_name']),
                "driver": str(row['driver_name']) if pd.notna(row['driver_name']) else "N/A",
                "address": str(row['to_customer_address'])[:80],
                "dist_center": round(row['dist_from_center'], 2),
                "nearest_dist": round(row['nearest_neighbor_dist'], 2),
                "avg_dist": round(row['avg_dist_to_others'], 2),
                "marginal_cost": round(row['marginal_cost'], 2),
                "cluster_strict": int(row['cluster_strict']),
                "cluster_medium": int(row['cluster_medium']),
                "outlier_strict": bool(row['is_outlier_strict']),
                "outlier_medium": bool(row['is_outlier_medium']),
                "is_boundary": bool(row['is_boundary']),
                "score": round(row['composite_score'], 1),
                "recommendation": row['recommendation'],
                "priority": int(row['priority'])
            },
            "geometry": {"type": "Point", "coordinates": [row['to_longitude'], row['to_latitude']]}
        })
    
    geojson = {"type": "FeatureCollection", "features": features}
    
    # Save GeoJSON
    with open("delivery_points_advanced.geojson", "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False, indent=2)
    
    # Statistics
    rec_counts = df['recommendation'].value_counts().to_dict()
    outlier_strict_count = df['is_outlier_strict'].sum()
    outlier_medium_count = df['is_outlier_medium'].sum()
    avg_dist_center = df['dist_from_center'].mean()
    max_dist_center = df['dist_from_center'].max()
    
    # Top problematic points
    top_issues = df.nlargest(10, 'composite_score')[
        ['to_customer_code', 'to_ward_name', 'total_order', 'dist_from_center', 
         'marginal_cost', 'composite_score', 'recommendation']
    ].to_dict('records')
    
    html = f'''<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>🚚 Advanced Logistics Optimizer - Chachoengsao</title>
    <script src='https://api.mapbox.com/mapbox-gl-js/v2.15.0/mapbox-gl.js'></script>
    <link href='https://api.mapbox.com/mapbox-gl-js/v2.15.0/mapbox-gl.css' rel='stylesheet' />
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; font-family: 'Segoe UI', sans-serif; }}
        
        body {{ 
            background: linear-gradient(135deg, #0f0f1a 0%, #1a1a2e 50%, #16213e 100%);
            min-height: 100vh; 
            color: #e0e0e0;
        }}
        
        .header {{
            background: linear-gradient(90deg, #1a1a2e 0%, #2d1b4e 50%, #1e3a5f 100%);
            padding: 15px 30px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 2px solid #00d9ff;
            box-shadow: 0 4px 30px rgba(0,217,255,0.2);
        }}
        
        .header h1 {{
            font-size: 1.6rem;
            background: linear-gradient(90deg, #00d9ff, #00ff88, #ff6b6b);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            animation: gradient 3s ease infinite;
        }}
        
        @keyframes gradient {{
            0%, 100% {{ filter: hue-rotate(0deg); }}
            50% {{ filter: hue-rotate(30deg); }}
        }}
        
        .kpi-bar {{
            display: flex;
            gap: 15px;
        }}
        
        .kpi {{
            background: rgba(255,255,255,0.05);
            padding: 10px 20px;
            border-radius: 10px;
            text-align: center;
            border: 1px solid rgba(255,255,255,0.1);
        }}
        
        .kpi-value {{
            font-size: 1.5rem;
            font-weight: bold;
        }}
        
        .kpi-label {{
            font-size: 0.7rem;
            color: #888;
        }}
        
        .main {{
            display: grid;
            grid-template-columns: 1fr 380px;
            gap: 15px;
            padding: 15px;
            height: calc(100vh - 80px);
        }}
        
        .map-container {{
            background: #1e1e30;
            border-radius: 15px;
            overflow: hidden;
            position: relative;
            border: 1px solid rgba(255,255,255,0.1);
        }}
        
        #map {{ width: 100%; height: 100%; }}
        
        .map-controls {{
            position: absolute;
            top: 15px;
            left: 15px;
            z-index: 1000;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        
        .map-btn {{
            background: rgba(30,30,48,0.95);
            border: 1px solid rgba(0,217,255,0.3);
            color: #fff;
            padding: 10px 15px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 0.85rem;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .map-btn:hover {{
            background: rgba(0,217,255,0.2);
            border-color: #00d9ff;
            transform: translateX(5px);
        }}
        
        .map-btn.active {{
            background: rgba(0,217,255,0.3);
            border-color: #00d9ff;
        }}
        
        .sidebar {{
            display: flex;
            flex-direction: column;
            gap: 12px;
            overflow-y: auto;
        }}
        
        .card {{
            background: linear-gradient(145deg, #1e1e30 0%, #252545 100%);
            border-radius: 12px;
            padding: 15px;
            border: 1px solid rgba(255,255,255,0.05);
        }}
        
        .card h3 {{
            color: #00d9ff;
            font-size: 0.95rem;
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 8px;
        }}
        
        .stat {{
            background: rgba(0,0,0,0.2);
            padding: 12px;
            border-radius: 8px;
            text-align: center;
        }}
        
        .stat-val {{
            font-size: 1.4rem;
            font-weight: bold;
        }}
        
        .stat-lbl {{
            font-size: 0.7rem;
            color: #888;
            margin-top: 4px;
        }}
        
        .problem-list {{
            max-height: 250px;
            overflow-y: auto;
        }}
        
        .problem-item {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 10px;
            margin: 5px 0;
            background: rgba(0,0,0,0.2);
            border-radius: 8px;
            border-left: 4px solid;
            cursor: pointer;
            transition: all 0.2s;
        }}
        
        .problem-item:hover {{
            background: rgba(255,255,255,0.05);
            transform: translateX(5px);
        }}
        
        .problem-item.remove {{ border-color: #ff4757; }}
        .problem-item.review {{ border-color: #ffa502; }}
        .problem-item.consider {{ border-color: #ffdd59; }}
        .problem-item.keep {{ border-color: #2ed573; }}
        
        .item-info {{ flex: 1; }}
        .item-code {{ font-weight: bold; font-size: 0.9rem; }}
        .item-ward {{ font-size: 0.75rem; color: #888; }}
        .item-meta {{ font-size: 0.7rem; color: #666; margin-top: 3px; }}
        
        .item-score {{
            font-size: 0.85rem;
            padding: 4px 10px;
            border-radius: 15px;
            font-weight: bold;
        }}
        
        .score-high {{ background: rgba(255,71,87,0.3); color: #ff4757; }}
        .score-medium {{ background: rgba(255,165,2,0.3); color: #ffa502; }}
        .score-low {{ background: rgba(46,213,115,0.3); color: #2ed573; }}
        
        .legend {{
            display: grid;
            grid-template-columns: repeat(2, 1fr);
            gap: 6px;
        }}
        
        .legend-item {{
            display: flex;
            align-items: center;
            gap: 8px;
            font-size: 0.75rem;
            padding: 5px;
            background: rgba(0,0,0,0.2);
            border-radius: 5px;
        }}
        
        .legend-dot {{
            width: 12px;
            height: 12px;
            border-radius: 50%;
        }}
        
        .chart-container {{
            height: 120px;
        }}
        
        .filter-section {{
            display: flex;
            flex-wrap: wrap;
            gap: 5px;
        }}
        
        .filter-btn {{
            padding: 6px 12px;
            border-radius: 15px;
            border: 1px solid rgba(255,255,255,0.2);
            background: transparent;
            color: #aaa;
            font-size: 0.75rem;
            cursor: pointer;
            transition: all 0.2s;
        }}
        
        .filter-btn:hover, .filter-btn.active {{
            background: rgba(0,217,255,0.2);
            border-color: #00d9ff;
            color: #fff;
        }}
        
        .mapboxgl-popup-content {{
            background: rgba(30,30,48,0.98) !important;
            color: #fff !important;
            border-radius: 12px !important;
            padding: 0 !important;
            border: 1px solid rgba(0,217,255,0.3) !important;
            overflow: hidden;
            min-width: 280px;
        }}
        
        .popup-header {{
            background: linear-gradient(90deg, #0f3460, #533483);
            padding: 12px 15px;
            border-bottom: 1px solid rgba(255,255,255,0.1);
        }}
        
        .popup-title {{
            font-weight: bold;
            color: #fff;
            font-size: 1rem;
        }}
        
        .popup-subtitle {{
            font-size: 0.75rem;
            color: #aaa;
        }}
        
        .popup-body {{
            padding: 12px 15px;
        }}
        
        .popup-row {{
            display: flex;
            justify-content: space-between;
            padding: 4px 0;
            border-bottom: 1px solid rgba(255,255,255,0.05);
        }}
        
        .popup-label {{ color: #888; font-size: 0.8rem; }}
        .popup-value {{ color: #fff; font-weight: 500; font-size: 0.85rem; }}
        
        .popup-badge {{
            display: inline-block;
            padding: 4px 12px;
            border-radius: 15px;
            font-size: 0.75rem;
            font-weight: bold;
            margin-top: 10px;
        }}
        
        .badge-remove {{ background: #ff4757; }}
        .badge-review {{ background: #ffa502; color: #000; }}
        .badge-consider {{ background: #ffdd59; color: #000; }}
        .badge-keep {{ background: #2ed573; color: #000; }}
        
        .mapboxgl-popup-close-button {{
            color: #fff !important;
            font-size: 18px !important;
            padding: 5px 10px !important;
        }}
        
        ::-webkit-scrollbar {{ width: 6px; }}
        ::-webkit-scrollbar-track {{ background: rgba(0,0,0,0.2); border-radius: 3px; }}
        ::-webkit-scrollbar-thumb {{ background: rgba(0,217,255,0.3); border-radius: 3px; }}
        ::-webkit-scrollbar-thumb:hover {{ background: rgba(0,217,255,0.5); }}
    </style>
</head>
<body>
    <div class="header">
        <div>
            <h1>🚚 Advanced Logistics Optimizer</h1>
            <div style="color: #888; font-size: 0.8rem;">Chachoengsao Province, Thailand • 36 Delivery Points</div>
        </div>
        <div class="kpi-bar">
            <div class="kpi">
                <div class="kpi-value" style="color: #00ff88;">{total_tsp:.0f}km</div>
                <div class="kpi-label">Tổng TSP</div>
            </div>
            <div class="kpi">
                <div class="kpi-value" style="color: #ff4757;">{rec_counts.get('Nên loại bỏ', 0)}</div>
                <div class="kpi-label">Nên loại bỏ</div>
            </div>
            <div class="kpi">
                <div class="kpi-value" style="color: #ffa502;">{rec_counts.get('Cần xem xét', 0)}</div>
                <div class="kpi-label">Cần xem xét</div>
            </div>
            <div class="kpi">
                <div class="kpi-value" style="color: #2ed573;">{rec_counts.get('Giữ lại', 0)}</div>
                <div class="kpi-label">Giữ lại</div>
            </div>
        </div>
    </div>
    
    <div class="main">
        <div class="map-container">
            <div id="map"></div>
            <div class="map-controls">
                <button class="map-btn active" onclick="toggleLayer('all')">🗺️ Tất cả điểm</button>
                <button class="map-btn" onclick="toggleLayer('outliers')">⚠️ Chỉ Outliers</button>
                <button class="map-btn" onclick="toggleHeatmap()">🔥 Heatmap đơn hàng</button>
                <button class="map-btn" onclick="toggleConvexHull()">📐 Convex Hull</button>
                <button class="map-btn" onclick="toggleClusters()">🔵 Clusters (eps=3km)</button>
                <button class="map-btn" onclick="fitBounds()">🎯 Fit to bounds</button>
            </div>
        </div>
        
        <div class="sidebar">
            <div class="card">
                <h3>📊 Thống kê phân tích</h3>
                <div class="stats-grid">
                    <div class="stat">
                        <div class="stat-val" style="color: #00d9ff;">36</div>
                        <div class="stat-lbl">Tổng điểm</div>
                    </div>
                    <div class="stat">
                        <div class="stat-val" style="color: #ff6b6b;">{outlier_strict_count}</div>
                        <div class="stat-lbl">Outlier (3km)</div>
                    </div>
                    <div class="stat">
                        <div class="stat-val" style="color: #ffd93d;">{outlier_medium_count}</div>
                        <div class="stat-lbl">Outlier (4km)</div>
                    </div>
                    <div class="stat">
                        <div class="stat-val" style="color: #6bcb77;">{avg_dist_center:.1f}km</div>
                        <div class="stat-lbl">TB từ tâm</div>
                    </div>
                </div>
            </div>
            
            <div class="card">
                <h3>🎯 Lọc theo khuyến nghị</h3>
                <div class="filter-section">
                    <button class="filter-btn active" onclick="filterPoints('all')">Tất cả (36)</button>
                    <button class="filter-btn" onclick="filterPoints('remove')">Nên loại ({rec_counts.get('Nên loại bỏ', 0)})</button>
                    <button class="filter-btn" onclick="filterPoints('review')">Xem xét ({rec_counts.get('Cần xem xét', 0)})</button>
                    <button class="filter-btn" onclick="filterPoints('consider')">Cân nhắc ({rec_counts.get('Có thể cân nhắc', 0)})</button>
                    <button class="filter-btn" onclick="filterPoints('keep')">Giữ lại ({rec_counts.get('Giữ lại', 0)})</button>
                </div>
            </div>
            
            <div class="card">
                <h3>🔍 Chú thích màu</h3>
                <div class="legend">
                    <div class="legend-item">
                        <div class="legend-dot" style="background: #ff4757;"></div>
                        <span>Nên loại bỏ</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-dot" style="background: #ffa502;"></div>
                        <span>Cần xem xét</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-dot" style="background: #ffdd59;"></div>
                        <span>Có thể cân nhắc</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-dot" style="background: #2ed573;"></div>
                        <span>Giữ lại</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-dot" style="background: #00d9ff;"></div>
                        <span>Centroid</span>
                    </div>
                    <div class="legend-item">
                        <div class="legend-dot" style="background: #9c88ff;"></div>
                        <span>Convex Hull</span>
                    </div>
                </div>
            </div>
            
            <div class="card" style="flex: 1;">
                <h3>📋 Top 10 điểm có vấn đề</h3>
                <div class="problem-list" id="problemList">
                    {"".join([f'''
                    <div class="problem-item {'remove' if p['recommendation']=='Nên loại bỏ' else 'review' if p['recommendation']=='Cần xem xét' else 'consider' if p['recommendation']=='Có thể cân nhắc' else 'keep'}" 
                         onclick="flyToPoint({p['to_customer_code']})">
                        <div class="item-info">
                            <div class="item-code">KH: {p['to_customer_code']}</div>
                            <div class="item-ward">{p['to_ward_name']}</div>
                            <div class="item-meta">Đơn: {p['total_order']} | Khoảng cách: {p['dist_from_center']:.1f}km | MC: {p['marginal_cost']:.1f}km</div>
                        </div>
                        <div class="item-score {'score-high' if p['composite_score']>=40 else 'score-medium' if p['composite_score']>=25 else 'score-low'}">{p['composite_score']:.0f}</div>
                    </div>
                    ''' for p in top_issues])}
                </div>
            </div>
        </div>
    </div>
    
    <script>
        mapboxgl.accessToken = '{MAPBOX_API_KEY}';
        
        const geojson = {json.dumps(geojson)};
        const centroid = [{centroid[1]}, {centroid[0]}];
        
        // Point lookup for fly to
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
            zoom: 10,
            pitch: 30
        }});
        
        map.addControl(new mapboxgl.NavigationControl());
        
        let heatmapVisible = false;
        let hullVisible = false;
        let clustersVisible = false;
        let currentFilter = 'all';
        
        // Calculate convex hull points
        const deliveryPoints = geojson.features.filter(f => f.properties.type === 'delivery');
        const boundaryPoints = deliveryPoints.filter(f => f.properties.is_boundary);
        const hullCoords = boundaryPoints.map(f => f.geometry.coordinates);
        if (hullCoords.length > 2) {{
            hullCoords.push(hullCoords[0]); // Close the polygon
        }}
        
        map.on('load', () => {{
            // Source
            map.addSource('points', {{ type: 'geojson', data: geojson }});
            
            // Convex Hull polygon
            if (hullCoords.length > 2) {{
                map.addSource('hull', {{
                    type: 'geojson',
                    data: {{
                        type: 'Feature',
                        geometry: {{ type: 'Polygon', coordinates: [hullCoords] }}
                    }}
                }});
                
                map.addLayer({{
                    id: 'hull-fill',
                    type: 'fill',
                    source: 'hull',
                    layout: {{ visibility: 'none' }},
                    paint: {{
                        'fill-color': '#9c88ff',
                        'fill-opacity': 0.15
                    }}
                }});
                
                map.addLayer({{
                    id: 'hull-line',
                    type: 'line',
                    source: 'hull',
                    layout: {{ visibility: 'none' }},
                    paint: {{
                        'line-color': '#9c88ff',
                        'line-width': 2,
                        'line-dasharray': [3, 2]
                    }}
                }});
            }}
            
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
                    'heatmap-color': [
                        'interpolate', ['linear'], ['heatmap-density'],
                        0, 'rgba(0,0,255,0)',
                        0.2, '#00d9ff',
                        0.4, '#00ff88',
                        0.6, '#ffdd59',
                        0.8, '#ffa502',
                        1, '#ff4757'
                    ],
                    'heatmap-radius': 40,
                    'heatmap-opacity': 0.8
                }}
            }});
            
            // Remove points
            map.addLayer({{
                id: 'points-remove',
                type: 'circle',
                source: 'points',
                filter: ['all', ['==', ['get', 'type'], 'delivery'], ['==', ['get', 'recommendation'], 'Nên loại bỏ']],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'orders'], 0, 8, 500, 22],
                    'circle-color': '#ff4757',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2,
                    'circle-opacity': 0.9
                }}
            }});
            
            // Review points
            map.addLayer({{
                id: 'points-review',
                type: 'circle',
                source: 'points',
                filter: ['all', ['==', ['get', 'type'], 'delivery'], ['==', ['get', 'recommendation'], 'Cần xem xét']],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'orders'], 0, 8, 500, 22],
                    'circle-color': '#ffa502',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2,
                    'circle-opacity': 0.9
                }}
            }});
            
            // Consider points
            map.addLayer({{
                id: 'points-consider',
                type: 'circle',
                source: 'points',
                filter: ['all', ['==', ['get', 'type'], 'delivery'], ['==', ['get', 'recommendation'], 'Có thể cân nhắc']],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'orders'], 0, 8, 500, 22],
                    'circle-color': '#ffdd59',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2,
                    'circle-opacity': 0.9
                }}
            }});
            
            // Keep points
            map.addLayer({{
                id: 'points-keep',
                type: 'circle',
                source: 'points',
                filter: ['all', ['==', ['get', 'type'], 'delivery'], ['==', ['get', 'recommendation'], 'Giữ lại']],
                paint: {{
                    'circle-radius': ['interpolate', ['linear'], ['get', 'orders'], 0, 8, 500, 22],
                    'circle-color': '#2ed573',
                    'circle-stroke-color': '#fff',
                    'circle-stroke-width': 2,
                    'circle-opacity': 0.9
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
                    'text-field': ['get', 'code'],
                    'text-size': 9,
                    'text-offset': [0, 1.8],
                    'text-anchor': 'top'
                }},
                paint: {{
                    'text-color': '#fff',
                    'text-halo-color': '#000',
                    'text-halo-width': 1
                }}
            }});
            
            // Cluster circles (for DBSCAN visualization)
            map.addLayer({{
                id: 'cluster-circles',
                type: 'circle',
                source: 'points',
                filter: ['all', ['==', ['get', 'type'], 'delivery'], ['==', ['get', 'outlier_strict'], true]],
                layout: {{ visibility: 'none' }},
                paint: {{
                    'circle-radius': 25,
                    'circle-color': 'transparent',
                    'circle-stroke-color': '#ff4757',
                    'circle-stroke-width': 3,
                    'circle-stroke-opacity': 0.8
                }}
            }});
            
            // Click handlers
            const layers = ['points-remove', 'points-review', 'points-consider', 'points-keep', 'centroid'];
            
            layers.forEach(layer => {{
                map.on('click', layer, (e) => {{
                    const p = e.features[0].properties;
                    const coords = e.features[0].geometry.coordinates;
                    
                    let html = '';
                    if (p.type === 'centroid') {{
                        html = `
                            <div class="popup-header">
                                <div class="popup-title">📍 Centroid (Tâm khu vực)</div>
                            </div>
                            <div class="popup-body">
                                <p>Đây là trung tâm địa lý của 36 điểm giao hàng</p>
                            </div>
                        `;
                    }} else {{
                        const badgeClass = p.recommendation === 'Nên loại bỏ' ? 'badge-remove' :
                                          p.recommendation === 'Cần xem xét' ? 'badge-review' :
                                          p.recommendation === 'Có thể cân nhắc' ? 'badge-consider' : 'badge-keep';
                        
                        html = `
                            <div class="popup-header">
                                <div class="popup-title">📦 KH: ${{p.code}}</div>
                                <div class="popup-subtitle">${{p.ward}} • ${{p.district}}</div>
                            </div>
                            <div class="popup-body">
                                <div class="popup-row"><span class="popup-label">Đơn hàng</span><span class="popup-value">${{p.orders}}</span></div>
                                <div class="popup-row"><span class="popup-label">3PL</span><span class="popup-value">${{p.tpl}}</span></div>
                                <div class="popup-row"><span class="popup-label">Tài xế</span><span class="popup-value">${{p.driver}}</span></div>
                                <div class="popup-row"><span class="popup-label">Khoảng cách đến tâm</span><span class="popup-value">${{p.dist_center}} km</span></div>
                                <div class="popup-row"><span class="popup-label">Khoảng cách đến điểm gần nhất</span><span class="popup-value">${{p.nearest_dist}} km</span></div>
                                <div class="popup-row"><span class="popup-label">TB khoảng cách</span><span class="popup-value">${{p.avg_dist}} km</span></div>
                                <div class="popup-row"><span class="popup-label">Chi phí biên (Marginal Cost)</span><span class="popup-value">${{p.marginal_cost}} km</span></div>
                                <div class="popup-row"><span class="popup-label">Outlier (eps=3km)</span><span class="popup-value">${{p.outlier_strict ? '⚠️ CÓ' : '✅ Không'}}</span></div>
                                <div class="popup-row"><span class="popup-label">Nằm trên biên (Boundary)</span><span class="popup-value">${{p.is_boundary ? '⚠️ CÓ' : '✅ Không'}}</span></div>
                                <div class="popup-row"><span class="popup-label">Điểm tổng hợp</span><span class="popup-value" style="font-weight:bold;color:#00d9ff;">${{p.score}}</span></div>
                                <div style="text-align:center;">
                                    <span class="popup-badge ${{badgeClass}}">${{p.recommendation}}</span>
                                </div>
                            </div>
                        `;
                    }}
                    
                    new mapboxgl.Popup()
                        .setLngLat(coords)
                        .setHTML(html)
                        .addTo(map);
                }});
                
                map.on('mouseenter', layer, () => {{ map.getCanvas().style.cursor = 'pointer'; }});
                map.on('mouseleave', layer, () => {{ map.getCanvas().style.cursor = ''; }});
            }});
        }});
        
        function toggleLayer(type) {{
            document.querySelectorAll('.map-btn').forEach(b => b.classList.remove('active'));
            event.target.classList.add('active');
            
            const layers = ['points-remove', 'points-review', 'points-consider', 'points-keep'];
            
            if (type === 'all') {{
                layers.forEach(l => map.setLayoutProperty(l, 'visibility', 'visible'));
            }} else if (type === 'outliers') {{
                layers.forEach(l => {{
                    const vis = (l === 'points-remove' || l === 'points-review') ? 'visible' : 'none';
                    map.setLayoutProperty(l, 'visibility', vis);
                }});
            }}
        }}
        
        function toggleHeatmap() {{
            heatmapVisible = !heatmapVisible;
            map.setLayoutProperty('heatmap', 'visibility', heatmapVisible ? 'visible' : 'none');
            event.target.classList.toggle('active', heatmapVisible);
        }}
        
        function toggleConvexHull() {{
            hullVisible = !hullVisible;
            if (map.getLayer('hull-fill')) {{
                map.setLayoutProperty('hull-fill', 'visibility', hullVisible ? 'visible' : 'none');
                map.setLayoutProperty('hull-line', 'visibility', hullVisible ? 'visible' : 'none');
            }}
            event.target.classList.toggle('active', hullVisible);
        }}
        
        function toggleClusters() {{
            clustersVisible = !clustersVisible;
            map.setLayoutProperty('cluster-circles', 'visibility', clustersVisible ? 'visible' : 'none');
            event.target.classList.toggle('active', clustersVisible);
        }}
        
        function fitBounds() {{
            const bounds = new mapboxgl.LngLatBounds();
            geojson.features.forEach(f => bounds.extend(f.geometry.coordinates));
            map.fitBounds(bounds, {{ padding: 60 }});
        }}
        
        function filterPoints(type) {{
            document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
            event.target.classList.add('active');
            currentFilter = type;
            
            const layers = ['points-remove', 'points-review', 'points-consider', 'points-keep'];
            const layerMap = {{
                'remove': 'points-remove',
                'review': 'points-review',
                'consider': 'points-consider',
                'keep': 'points-keep'
            }};
            
            if (type === 'all') {{
                layers.forEach(l => map.setLayoutProperty(l, 'visibility', 'visible'));
            }} else {{
                layers.forEach(l => {{
                    map.setLayoutProperty(l, 'visibility', l === layerMap[type] ? 'visible' : 'none');
                }});
            }}
        }}
        
        function flyToPoint(code) {{
            const coords = pointLookup[code.toString()];
            if (coords) {{
                map.flyTo({{
                    center: coords,
                    zoom: 14,
                    pitch: 45,
                    duration: 1500
                }});
            }}
        }}
    </script>
</body>
</html>'''
    
    return html

def main():
    print("="*60)
    print("🚚 ADVANCED LOGISTICS OPTIMIZATION")
    print("   Multi-parameter DBSCAN Analysis")
    print("="*60)
    
    # Load and analyze
    df = load_data()
    print(f"✅ Loaded {len(df)} delivery points")
    
    df, centroid, total_tsp = calculate_all_metrics(df)
    
    # Print results
    print(f"\n📊 PHÂN TÍCH KẾT QUẢ:")
    print(f"   - Tổng quãng đường TSP: {total_tsp:.2f} km")
    print(f"   - Centroid: ({centroid[0]:.4f}, {centroid[1]:.4f})")
    
    print(f"\n📈 DBSCAN RESULTS:")
    print(f"   - Outliers (eps=3km): {df['is_outlier_strict'].sum()}")
    print(f"   - Outliers (eps=4km): {df['is_outlier_medium'].sum()}")
    print(f"   - Outliers (eps=5km): {df['is_outlier_loose'].sum()}")
    
    print(f"\n🎯 KHUYẾN NGHỊ:")
    print(df['recommendation'].value_counts())
    
    # Generate dashboard
    html = generate_advanced_dashboard(df, centroid, total_tsp)
    
    with open("advanced_dashboard.html", "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\n✅ Saved: advanced_dashboard.html")
    
    # Export analysis
    export_cols = [
        'to_customer_code', 'total_order', 'to_ward_name', 'to_district_name',
        'tpl_name', 'driver_name', 'to_latitude', 'to_longitude',
        'dist_from_center', 'nearest_neighbor_dist', 'avg_dist_to_others',
        'marginal_cost', 'cluster_strict', 'is_outlier_strict',
        'cluster_medium', 'is_outlier_medium', 'is_boundary',
        'composite_score', 'recommendation', 'priority'
    ]
    
    df_export = df[export_cols].sort_values('composite_score', ascending=False)
    df_export.to_excel("advanced_analysis.xlsx", index=False)
    print(f"✅ Saved: advanced_analysis.xlsx")
    
    # Print top issues
    print(f"\n🔴 TOP 10 ĐIỂM CẦN XEM XÉT:")
    top10 = df.nlargest(10, 'composite_score')
    for i, (_, row) in enumerate(top10.iterrows(), 1):
        print(f"   {i}. KH {row['to_customer_code']} | {row['to_ward_name']} | "
              f"Đơn: {row['total_order']} | Score: {row['composite_score']:.1f} | {row['recommendation']}")
    
    return df

if __name__ == "__main__":
    result = main()
