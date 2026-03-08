import urllib.request, json, time

print("Triggering /admin/reload for all 8 funds...")
print("(This may take 1-2 minutes as it scrapes each fund)")
print()

req = urllib.request.Request(
    'http://localhost:8000/admin/reload',
    data=b'[]',
    method='POST',
    headers={'Content-Type': 'application/json'}
)

start = time.time()
try:
    r = urllib.request.urlopen(req, timeout=300)  # 5-minute timeout
    data = json.loads(r.read())
    elapsed = int(time.time() - start)

    print(f"Completed in {elapsed}s")
    print()
    for result in data.get('results', []):
        icon = "✅" if result['status'] == 'success' else "❌"
        src  = result.get('source', 'none')
        cnt  = result.get('holdings_count', 0)
        dur  = result.get('duration_ms', 0)
        print(f"  {icon} {result['fund_id']:20s} {cnt:3d} holdings  [{src}]  {dur}ms")
except Exception as e:
    print(f"Error: {e}")
