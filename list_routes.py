import sys
sys.path.insert(0, r'C:\Users\ASUS\Desktop\thedini')
from app import create_app
app = create_app()
print('App OK. Routes registered:')
for rule in app.url_map.iter_rules():
    print(f'  {rule.rule} -> {rule.endpoint}')