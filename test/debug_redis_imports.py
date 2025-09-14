#!/usr/bin/env python3
"""
Debug script to check Redis imports and find the correct ones
"""
import redis

print(f"Redis version: {redis.__version__}")

# Check what's available in redis.commands.search
try:
    import redis.commands.search
    print("✅ redis.commands.search module exists")
    print(f"   Available: {dir(redis.commands.search)}")
except ImportError as e:
    print(f"❌ redis.commands.search import failed: {e}")

# Check for field imports
try:
    from redis.commands.search.field import VectorField, TextField
    print("✅ VectorField and TextField imported from redis.commands.search.field")
except ImportError as e:
    print(f"❌ Field imports failed: {e}")

# Check for indexDefinition
try:
    from redis.commands.search.index_definition import IndexDefinition, IndexType
    print("✅ IndexDefinition imported from redis.commands.search.indexDefinition")
except ImportError as e:
    print(f"❌ IndexDefinition import failed: {e}")

# Check alternative paths
print("\n=== Checking alternative import paths ===")
try:
    import redis.commands.search.field as field_module
    print(f"Field module contents: {dir(field_module)}")
except:
    print("No field module")

try:
    import redis.commands.search.index as index_module  
    print(f"Index module contents: {dir(index_module)}")
except:
    print("No index module")

# Check if we can create index directly
print("\n=== Testing Redis connection ===")
try:
    r = redis.Redis(host='localhost', port=6379, decode_responses=True)
    r.ping()
    print("✅ Redis connection works")
    
    # Check if FT commands are available
    try:
        info = r.execute_command('FT._LIST')
        print(f"✅ Redis Search available - existing indices: {info}")
    except Exception as e:
        print(f"❌ Redis Search not available: {e}")
        print("💡 Make sure you're using Redis Stack")
        
except Exception as e:
    print(f"❌ Redis connection failed: {e}")

print("\n=== Recommended solution ===")
print("If Redis Search commands are available but imports fail:")
print("1. We can use raw Redis commands instead of Python imports")
print("2. Or simplify to just use manual search")