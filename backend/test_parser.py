from app.utils.parser import parse_employee_info_from_text

with open('../test_files/complete_employee.txt', 'r') as f:
    content = f.read()

print("=== File Content ===")
print(content)
print("\n=== Parsed Data ===")
data = parse_employee_info_from_text(content)
print(data)
print(f"\n=== Fields Found: {len(data)} ===")
for k, v in data.items():
    print(f"{k}: {v}")
