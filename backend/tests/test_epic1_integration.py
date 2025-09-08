"""
Epic 1 Integration Tests
Tests the integration of all Epic 1 components working together
"""
import pytest
import asyncio
import os
import time
from pathlib import Path
from typing import Generator
import docker
import requests
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import redis
import boto3
from botocore.client import Config

# Test configuration
API_URL = "http://localhost:8000"
REDIS_URL = "redis://localhost:6379/1"
MINIO_URL = "http://localhost:9000"


class TestDockerIntegration:
    """Test Docker services integration"""
    
    @pytest.fixture(scope="class")
    def docker_client(self):
        """Create Docker client"""
        return docker.from_env()
    
    def test_all_services_defined(self):
        """Test all required services are defined in docker-compose"""
        import yaml
        
        compose_file = Path(__file__).parent.parent.parent / "docker-compose.yml"
        with open(compose_file) as f:
            compose_config = yaml.safe_load(f)
        
        required_services = [
            "postgres", "redis", "minio", "minio-setup",
            "backend", "frontend", "db-init"
        ]
        
        services = compose_config.get("services", {})
        for service in required_services:
            assert service in services, f"Service {service} not defined in docker-compose"
    
    def test_service_dependencies(self):
        """Test service dependencies are correctly configured"""
        import yaml
        
        compose_file = Path(__file__).parent.parent.parent / "docker-compose.yml"
        with open(compose_file) as f:
            compose_config = yaml.safe_load(f)
        
        # Backend should depend on postgres, redis, minio
        backend_deps = compose_config["services"]["backend"].get("depends_on", {})
        assert "postgres" in backend_deps
        assert "redis" in backend_deps
        assert "minio" in backend_deps
        
        # db-init should depend on postgres
        db_init_deps = compose_config["services"]["db-init"].get("depends_on", {})
        assert "postgres" in db_init_deps
    
    def test_volume_mounts(self):
        """Test volumes are properly configured"""
        import yaml
        
        compose_file = Path(__file__).parent.parent.parent / "docker-compose.yml"
        with open(compose_file) as f:
            compose_config = yaml.safe_load(f)
        
        # Check persistent volumes
        volumes = compose_config.get("volumes", {})
        assert "postgres_data" in volumes
        assert "redis_data" in volumes
        assert "minio_data" in volumes
    
    def test_network_configuration(self):
        """Test network is properly configured"""
        import yaml
        
        compose_file = Path(__file__).parent.parent.parent / "docker-compose.yml"
        with open(compose_file) as f:
            compose_config = yaml.safe_load(f)
        
        # All services should be on the same network
        network_name = "meridian-network"
        for service_name, service_config in compose_config["services"].items():
            networks = service_config.get("networks", {})
            assert network_name in networks or "meridian-network" in networks, \
                f"Service {service_name} not on {network_name}"


class TestDatabaseIntegration:
    """Test database integration with pgvector"""
    
    @pytest.fixture
    def db_url(self):
        """Database URL for testing"""
        return "postgresql://meridian:meridian_dev@localhost:5432/meridian_db"
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_DOCKER"),
        reason="Set TEST_WITH_DOCKER=1 to run Docker tests"
    )
    def test_pgvector_operations(self, db_url):
        """Test pgvector operations work correctly"""
        engine = create_engine(db_url)
        
        with engine.connect() as conn:
            # Test vector extension
            result = conn.execute(text(
                "SELECT extname FROM pg_extension WHERE extname = 'vector'"
            ))
            assert result.fetchone() is not None, "pgvector extension not installed"
            
            # Test vector operations
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS test_vectors (
                    id serial PRIMARY KEY,
                    embedding vector(3)
                )
            """))
            conn.commit()
            
            # Insert test vectors
            conn.execute(text(
                "INSERT INTO test_vectors (embedding) VALUES ('[1,2,3]'), ('[4,5,6]')"
            ))
            conn.commit()
            
            # Test similarity search
            result = conn.execute(text(
                "SELECT embedding <-> '[1,2,3]' as distance FROM test_vectors ORDER BY distance LIMIT 1"
            ))
            distance = result.fetchone()[0]
            assert distance == 0.0, "Vector similarity search failed"
            
            # Cleanup
            conn.execute(text("DROP TABLE test_vectors"))
            conn.commit()
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_DOCKER"),
        reason="Set TEST_WITH_DOCKER=1 to run Docker tests"
    )
    def test_database_schema_complete(self, db_url):
        """Test all required tables exist"""
        engine = create_engine(db_url)
        
        with engine.connect() as conn:
            result = conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public'
            """))
            tables = [row[0] for row in result]
            
            required_tables = [
                "prompts", "runs", "prompt_runs", "source_results",
                "entities", "insights", "insight_evidence", 
                "insight_entities", "embeddings"
            ]
            
            for table in required_tables:
                assert table in tables, f"Table {table} not found"


class TestAPIIntegration:
    """Test API integration"""
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_API"),
        reason="Set TEST_WITH_API=1 to run API tests"
    )
    def test_api_health_check(self):
        """Test API health endpoint"""
        response = requests.get(f"{API_URL}/api/v1/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] in ["healthy", "degraded"]
        assert "services" in data
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_API"),
        reason="Set TEST_WITH_API=1 to run API tests"
    )
    def test_api_documentation(self):
        """Test API documentation endpoints"""
        # Swagger UI
        response = requests.get(f"{API_URL}/docs")
        assert response.status_code == 200
        assert "swagger" in response.text.lower()
        
        # ReDoc
        response = requests.get(f"{API_URL}/redoc")
        assert response.status_code == 200
        assert "redoc" in response.text.lower()
        
        # OpenAPI schema
        response = requests.get(f"{API_URL}/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        assert "openapi" in schema
        assert "paths" in schema
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_API"),
        reason="Set TEST_WITH_API=1 to run API tests"
    )
    def test_api_cors_headers(self):
        """Test CORS headers are properly set"""
        headers = {
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Content-Type"
        }
        
        response = requests.options(f"{API_URL}/api/v1/health", headers=headers)
        
        assert "access-control-allow-origin" in response.headers
        assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
        assert "access-control-allow-methods" in response.headers
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_API"),
        reason="Set TEST_WITH_API=1 to run API tests"
    )
    def test_api_rate_limiting(self):
        """Test rate limiting is working"""
        # Make many requests quickly
        api_key = "test-key"
        headers = {"x-api-key": api_key}
        
        responses = []
        for _ in range(70):  # Exceed the 60/minute limit
            response = requests.get(f"{API_URL}/api/v1/health", headers=headers)
            responses.append(response.status_code)
        
        # Should have some 429 responses
        assert 429 in responses, "Rate limiting not working"


class TestRedisIntegration:
    """Test Redis integration"""
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_DOCKER"),
        reason="Set TEST_WITH_DOCKER=1 to run Docker tests"
    )
    def test_redis_connection(self):
        """Test Redis connection and operations"""
        r = redis.from_url(REDIS_URL)
        
        # Test basic operations
        r.set("test_key", "test_value")
        assert r.get("test_key").decode() == "test_value"
        
        # Test expiry
        r.setex("expiry_key", 1, "value")
        assert r.get("expiry_key") is not None
        time.sleep(2)
        assert r.get("expiry_key") is None
        
        # Test list operations (for queue)
        r.lpush("test_queue", "job1", "job2", "job3")
        assert r.llen("test_queue") == 3
        job = r.rpop("test_queue")
        assert job.decode() == "job1"
        
        # Cleanup
        r.delete("test_key", "test_queue")
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_DOCKER"),
        reason="Set TEST_WITH_DOCKER=1 to run Docker tests"
    )
    def test_redis_pubsub(self):
        """Test Redis pub/sub for real-time updates"""
        r = redis.from_url(REDIS_URL)
        
        # Create pubsub
        pubsub = r.pubsub()
        pubsub.subscribe("test_channel")
        
        # Publish message
        r.publish("test_channel", "test_message")
        
        # Receive message
        message = pubsub.get_message(timeout=1)
        assert message is not None
        
        # Get actual message (skip subscription confirmation)
        message = pubsub.get_message(timeout=1)
        assert message["data"].decode() == "test_message"
        
        pubsub.close()


class TestMinIOIntegration:
    """Test MinIO S3 integration"""
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_DOCKER"),
        reason="Set TEST_WITH_DOCKER=1 to run Docker tests"
    )
    def test_minio_connection(self):
        """Test MinIO S3 connection"""
        s3_client = boto3.client(
            's3',
            endpoint_url=MINIO_URL,
            aws_access_key_id='minioadmin',
            aws_secret_access_key='minioadmin',
            config=Config(signature_version='s3v4'),
            region_name='us-east-1'
        )
        
        # List buckets
        response = s3_client.list_buckets()
        bucket_names = [bucket['Name'] for bucket in response['Buckets']]
        assert 'meridian-storage' in bucket_names
    
    @pytest.mark.skipif(
        not os.getenv("TEST_WITH_DOCKER"),
        reason="Set TEST_WITH_DOCKER=1 to run Docker tests"
    )
    def test_minio_operations(self):
        """Test MinIO S3 operations"""
        s3_client = boto3.client(
            's3',
            endpoint_url=MINIO_URL,
            aws_access_key_id='minioadmin',
            aws_secret_access_key='minioadmin',
            config=Config(signature_version='s3v4'),
            region_name='us-east-1'
        )
        
        bucket_name = 'meridian-storage'
        test_key = 'test-file.txt'
        test_content = b'Test content for MinIO'
        
        # Upload object
        s3_client.put_object(
            Bucket=bucket_name,
            Key=test_key,
            Body=test_content
        )
        
        # Download object
        response = s3_client.get_object(Bucket=bucket_name, Key=test_key)
        downloaded_content = response['Body'].read()
        assert downloaded_content == test_content
        
        # List objects
        response = s3_client.list_objects_v2(Bucket=bucket_name)
        object_keys = [obj['Key'] for obj in response.get('Contents', [])]
        assert test_key in object_keys
        
        # Delete object
        s3_client.delete_object(Bucket=bucket_name, Key=test_key)
        
        # Verify deletion
        response = s3_client.list_objects_v2(Bucket=bucket_name)
        object_keys = [obj['Key'] for obj in response.get('Contents', [])]
        assert test_key not in object_keys


class TestEndToEndIntegration:
    """Test end-to-end integration of all components"""
    
    @pytest.mark.skipif(
        not os.getenv("TEST_E2E"),
        reason="Set TEST_E2E=1 to run end-to-end tests"
    )
    async def test_complete_pipeline_flow(self):
        """Test complete pipeline flow from API to storage"""
        # This would test:
        # 1. API request to create a run
        # 2. Job queued in Redis
        # 3. Worker picks up job
        # 4. Data stored in PostgreSQL
        # 5. Files stored in MinIO
        # 6. Results retrievable via API
        
        # Note: This requires all services to be running
        pass


def run_integration_tests():
    """Run all integration tests with proper setup"""
    print("\n" + "="*60)
    print("Epic 1 Integration Tests")
    print("="*60)
    
    print("\nTo run these tests, ensure Docker services are running:")
    print("  docker-compose up -d postgres redis minio")
    print("\nThen run with environment variables:")
    print("  TEST_WITH_DOCKER=1 pytest test_epic1_integration.py -v")
    print("\nFor API tests, also start the backend:")
    print("  docker-compose up -d backend")
    print("  TEST_WITH_API=1 pytest test_epic1_integration.py -v")
    print("\nFor complete end-to-end tests:")
    print("  docker-compose up -d")
    print("  TEST_E2E=1 pytest test_epic1_integration.py -v")


if __name__ == "__main__":
    run_integration_tests()