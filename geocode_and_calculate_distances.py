"""
Geocode và Tính khoảng cách giữa 36 điểm giao hàng
==================================================
1. Sử dụng Mapbox Geocoding API để lấy tọa độ chính xác
2. Tính khoảng cách giữa tất cả các cặp điểm
3. Xuất ra file CSV
"""

import pandas as pd
import numpy as np
import requests
import time
import json
from itertools import combinations

# Mapbox API Key
MAPBOX_API_KEY = "pk.eyJ1Ijoia2FpZHJvZ2VyIiwiYSI6ImNtY3N3eDNwaDE4a2sydm9zbm5iNzg5ajQifQ.Pb8u43XvIHre0QHGEMIbRQ"

def geocode_address(address, ward, district, province, country="Thailand"):
    """
    Geocode địa chỉ sử dụng Mapbox Geocoding API
    """
    # Tạo chuỗi địa chỉ đầy đủ
    full_address = f"{ward}, {district}, {province}, {country}"
    
    # URL encode
    import urllib.parse
    encoded_address = urllib.parse.quote(full_address)
    
    url = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{encoded_address}.json"
    params = {
        "access_token": MAPBOX_API_KEY,
        "country": "TH",
        "limit": 1,
        "types": "place,locality,neighborhood,address"
    }
    
    try:
        response = requests.get(url, params=params, timeout=10)
        data = response.json()
        
        if data.get("features") and len(data["features"]) > 0:
            coords = data["features"][0]["geometry"]["coordinates"]
            place_name = data["features"][0].get("place_name", "")
            return {
                "longitude": coords[0],
                "latitude": coords[1],
                "place_name": place_name,
                "status": "success"
            }
        else:
            # Thử lại với địa chỉ đơn giản hơn
            simple_address = f"{district}, {province}, Thailand"
            encoded_simple = urllib.parse.quote(simple_address)
            url_simple = f"https://api.mapbox.com/geocoding/v5/mapbox.places/{encoded_simple}.json"
            
            response2 = requests.get(url_simple, params=params, timeout=10)
            data2 = response2.json()
            
            if data2.get("features") and len(data2["features"]) > 0:
                coords = data2["features"][0]["geometry"]["coordinates"]
                place_name = data2["features"][0].get("place_name", "")
                return {
                    "longitude": coords[0],
                    "latitude": coords[1],
                    "place_name": place_name,
                    "status": "success_district"
                }
            
            return {"longitude": None, "latitude": None, "place_name": "", "status": "not_found"}
            
    except Exception as e:
        print(f"   Error: {e}")
        return {"longitude": None, "latitude": None, "place_name": "", "status": f"error: {e}"}

def haversine_distance(lat1, lon1, lat2, lon2):
    """
    Tính khoảng cách Haversine giữa 2 điểm (km)
    """
    R = 6371  # Bán kính Trái Đất (km)
    
    lat1, lon1, lat2, lon2 = map(np.radians, [lat1, lon1, lat2, lon2])
    
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
    c = 2 * np.arcsin(np.sqrt(a))
    
    return R * c

def main():
    print("="*70)
    print("🚚 GEOCODING VÀ TÍNH KHOẢNG CÁCH - 36 ĐIỂM GIAO HÀNG")
    print("   Chachoengsao Province, Thailand")
    print("="*70)
    
    # 1. Load dữ liệu
    print("\n📁 Loading data...")
    df = pd.read_excel("data_thai_land.xlsx")
    print(f"   Loaded {len(df)} records")
    
    # 2. Geocode từng địa chỉ
    print("\n🌍 Geocoding addresses...")
    geocoded_results = []
    
    for idx, row in df.iterrows():
        customer_code = row['to_customer_code']
        address = str(row['to_customer_address'])
        ward = str(row['to_ward_name'])
        district = str(row['to_district_name'])
        province = str(row['to_province_name'])
        
        print(f"   [{idx+1}/36] KH {customer_code}: {ward}, {district}...", end=" ")
        
        result = geocode_address(address, ward, district, province)
        result['customer_code'] = customer_code
        result['index'] = idx
        geocoded_results.append(result)
        
        if result['status'] == 'success':
            print(f"✅ ({result['latitude']:.4f}, {result['longitude']:.4f})")
        elif result['status'] == 'success_district':
            print(f"⚠️ District level ({result['latitude']:.4f}, {result['longitude']:.4f})")
        else:
            print(f"❌ {result['status']}")
        
        # Rate limiting - Mapbox cho phép ~600 requests/minute
        time.sleep(0.15)
    
    # 3. Cập nhật tọa độ vào DataFrame
    print("\n📝 Updating coordinates...")
    for result in geocoded_results:
        if result['latitude'] is not None:
            df.loc[result['index'], 'to_latitude'] = result['latitude']
            df.loc[result['index'], 'to_longitude'] = result['longitude']
            df.loc[result['index'], 'geocode_status'] = result['status']
            df.loc[result['index'], 'geocode_place'] = result['place_name']
    
    # Kiểm tra các điểm không geocode được
    failed = df[df['to_latitude'].isna() | df['to_longitude'].isna()]
    if len(failed) > 0:
        print(f"\n⚠️ {len(failed)} points failed to geocode:")
        for _, row in failed.iterrows():
            print(f"   - KH {row['to_customer_code']}: {row['to_ward_name']}")
    
    # Lưu dữ liệu đã geocode
    df.to_excel("data_geocoded.xlsx", index=False)
    print(f"\n✅ Saved geocoded data: data_geocoded.xlsx")
    
    # 4. Tính khoảng cách giữa tất cả các cặp
    print("\n📏 Calculating distances between all pairs...")
    
    # Lọc các điểm có tọa độ hợp lệ
    df_valid = df.dropna(subset=['to_latitude', 'to_longitude']).copy()
    df_valid = df_valid.reset_index(drop=True)
    
    n = len(df_valid)
    print(f"   Valid points: {n}")
    
    # Tạo danh sách tất cả các cặp
    pairs = []
    
    for i in range(n):
        for j in range(n):
            if i != j:
                row_i = df_valid.iloc[i]
                row_j = df_valid.iloc[j]
                
                distance = haversine_distance(
                    row_i['to_latitude'], row_i['to_longitude'],
                    row_j['to_latitude'], row_j['to_longitude']
                )
                
                pairs.append({
                    'from_customer_code': row_i['to_customer_code'],
                    'from_ward': row_i['to_ward_name'],
                    'from_district': row_i['to_district_name'],
                    'from_latitude': row_i['to_latitude'],
                    'from_longitude': row_i['to_longitude'],
                    'to_customer_code': row_j['to_customer_code'],
                    'to_ward': row_j['to_ward_name'],
                    'to_district': row_j['to_district_name'],
                    'to_latitude': row_j['to_latitude'],
                    'to_longitude': row_j['to_longitude'],
                    'distance_km': round(distance, 2)
                })
    
    # Tạo DataFrame
    df_distances = pd.DataFrame(pairs)
    
    # Sắp xếp theo from_customer rồi distance
    df_distances = df_distances.sort_values(['from_customer_code', 'distance_km'])
    
    # 5. Lưu file CSV
    df_distances.to_csv("distance_pairs.csv", index=False, encoding='utf-8-sig')
    print(f"✅ Saved: distance_pairs.csv ({len(df_distances)} pairs)")
    
    # 6. Tạo Distance Matrix (ma trận khoảng cách)
    print("\n📊 Creating distance matrix...")
    
    customer_codes = df_valid['to_customer_code'].tolist()
    distance_matrix = np.zeros((n, n))
    
    for i in range(n):
        for j in range(n):
            if i != j:
                distance_matrix[i, j] = haversine_distance(
                    df_valid.iloc[i]['to_latitude'], df_valid.iloc[i]['to_longitude'],
                    df_valid.iloc[j]['to_latitude'], df_valid.iloc[j]['to_longitude']
                )
    
    # Tạo DataFrame cho matrix
    df_matrix = pd.DataFrame(distance_matrix, 
                            index=customer_codes, 
                            columns=customer_codes)
    df_matrix = df_matrix.round(2)
    df_matrix.to_csv("distance_matrix.csv", encoding='utf-8-sig')
    print(f"✅ Saved: distance_matrix.csv ({n}x{n} matrix)")
    
    # 7. Thống kê
    print("\n" + "="*70)
    print("📈 THỐNG KÊ KHOẢNG CÁCH")
    print("="*70)
    
    distances = df_distances['distance_km'].values
    
    print(f"\n   Tổng số cặp: {len(df_distances)}")
    print(f"   Khoảng cách nhỏ nhất: {distances.min():.2f} km")
    print(f"   Khoảng cách lớn nhất: {distances.max():.2f} km")
    print(f"   Khoảng cách trung bình: {distances.mean():.2f} km")
    print(f"   Độ lệch chuẩn: {distances.std():.2f} km")
    
    # Top 10 cặp xa nhất
    print(f"\n🔴 TOP 10 CẶP XA NHẤT:")
    top_far = df_distances.nlargest(10, 'distance_km')
    for _, row in top_far.iterrows():
        print(f"   {row['from_customer_code']} → {row['to_customer_code']}: {row['distance_km']:.2f} km")
    
    # Top 10 cặp gần nhất
    print(f"\n🟢 TOP 10 CẶP GẦN NHẤT:")
    top_near = df_distances.nsmallest(10, 'distance_km')
    for _, row in top_near.iterrows():
        print(f"   {row['from_customer_code']} → {row['to_customer_code']}: {row['distance_km']:.2f} km")
    
    # 8. Tạo file tóm tắt cho từng khách hàng
    print("\n📋 Creating customer summary...")
    
    summary = []
    for code in customer_codes:
        customer_distances = df_distances[df_distances['from_customer_code'] == code]['distance_km']
        customer_row = df_valid[df_valid['to_customer_code'] == code].iloc[0]
        
        summary.append({
            'customer_code': code,
            'ward': customer_row['to_ward_name'],
            'district': customer_row['to_district_name'],
            'latitude': customer_row['to_latitude'],
            'longitude': customer_row['to_longitude'],
            'total_orders': customer_row['total_order'],
            'min_distance_km': customer_distances.min(),
            'max_distance_km': customer_distances.max(),
            'avg_distance_km': customer_distances.mean(),
            'sum_distance_km': customer_distances.sum()
        })
    
    df_summary = pd.DataFrame(summary)
    df_summary = df_summary.sort_values('avg_distance_km', ascending=False)
    df_summary.to_csv("customer_distance_summary.csv", index=False, encoding='utf-8-sig')
    print(f"✅ Saved: customer_distance_summary.csv")
    
    # In top khách hàng xa nhất (trung bình)
    print(f"\n🔴 TOP 10 KHÁCH HÀNG XA NHẤT (Trung bình):")
    for _, row in df_summary.head(10).iterrows():
        print(f"   KH {row['customer_code']} ({row['ward']}): TB={row['avg_distance_km']:.2f}km, Max={row['max_distance_km']:.2f}km")
    
    print("\n" + "="*70)
    print("✅ HOÀN THÀNH!")
    print("="*70)
    print(f"\nCác file đã tạo:")
    print(f"   1. data_geocoded.xlsx - Dữ liệu với tọa độ mới")
    print(f"   2. distance_pairs.csv - Khoảng cách tất cả các cặp")
    print(f"   3. distance_matrix.csv - Ma trận khoảng cách")
    print(f"   4. customer_distance_summary.csv - Tóm tắt theo khách hàng")
    
    return df_valid, df_distances, df_matrix

if __name__ == "__main__":
    df_valid, df_distances, df_matrix = main()
