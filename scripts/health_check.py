#!/usr/bin/env python3
"""Health check script for all services."""

from __future__ import annotations

import argparse
import sys
import time
from typing import Dict, List, Tuple

import requests

SERVICES = {
    "agent_core": "http://localhost:8000/health",
    "agent_core_ready": "http://localhost:8000/ready",
    "ocr": "http://localhost:8081/health",
    "gene": "http://localhost:8082/health",
    "medical": "http://localhost:8083/health",
    "intervention": "http://localhost:8084/health",
    "dialogue": "http://localhost:8085/health",
    "streamlit": "http://localhost:8501/_stcore/health",
}

# Core services only (for quick checks)
CORE_SERVICES = {
    "agent_core": "http://localhost:8000/health",
    "ocr": "http://localhost:8081/health",
    "gene": "http://localhost:8082/health",
    "medical": "http://localhost:8083/health",
    "intervention": "http://localhost:8084/health",
    "dialogue": "http://localhost:8085/health",
}


def check_service(name: str, url: str, timeout: int = 5) -> Tuple[bool, str, dict]:
    """Check if a service is healthy."""
    try:
        resp = requests.get(url, timeout=timeout)
        if resp.status_code == 200:
            try:
                data = resp.json()
            except Exception:
                data = {"raw": resp.text[:100]}
            return True, "healthy", data
        return False, f"HTTP {resp.status_code}", {}
    except requests.Timeout:
        return False, "timeout", {}
    except requests.ConnectionError:
        return False, "connection_refused", {}
    except Exception as e:
        return False, str(e), {}


def run_health_checks(services: Dict[str, str], verbose: bool = False) -> List[Tuple[str, bool, str, dict]]:
    """Run health checks on all services."""
    results = []
    for name, url in services.items():
        healthy, status, data = check_service(name, url)
        results.append((name, healthy, status, data))
        if verbose:
            icon = "✅" if healthy else "❌"
            print(f"{icon} {name}: {status}")
            if data and healthy:
                for key, value in data.items():
                    print(f"   {key}: {value}")
    return results


def wait_for_services(services: Dict[str, str], timeout: int = 120, interval: int = 5) -> bool:
    """Wait for all services to become healthy."""
    start_time = time.time()
    print(f"Waiting for services to be healthy (timeout: {timeout}s)...")
    
    while time.time() - start_time < timeout:
        results = run_health_checks(services, verbose=False)
        healthy_count = sum(1 for _, healthy, _, _ in results if healthy)
        total_count = len(results)
        
        print(f"  {healthy_count}/{total_count} services healthy...")
        
        if healthy_count == total_count:
            print("All services are healthy! ✅")
            return True
        
        time.sleep(interval)
    
    print("Timeout waiting for services ❌")
    return False


def main():
    parser = argparse.ArgumentParser(description="Health check for Multi-Model Health Agent services")
    parser.add_argument("--wait", action="store_true", help="Wait for services to become healthy")
    parser.add_argument("--timeout", type=int, default=120, help="Timeout in seconds for --wait mode")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show detailed output")
    parser.add_argument("--service", "-s", help="Check specific service only")
    parser.add_argument("--core-only", action="store_true", help="Check core services only (exclude streamlit and ready)")
    args = parser.parse_args()
    
    services = CORE_SERVICES if args.core_only else SERVICES
    if args.service:
        if args.service not in SERVICES:
            print(f"Unknown service: {args.service}")
            print(f"Available services: {', '.join(SERVICES.keys())}")
            sys.exit(1)
        services = {args.service: SERVICES[args.service]}
    
    if args.wait:
        success = wait_for_services(services, timeout=args.timeout)
        sys.exit(0 if success else 1)
    
    print("=" * 50)
    print("Multi-Model Health Agent - Service Health Check")
    print("=" * 50)
    
    results = run_health_checks(services, verbose=True)
    
    print("=" * 50)
    healthy_count = sum(1 for _, healthy, _, _ in results if healthy)
    total_count = len(results)
    print(f"Summary: {healthy_count}/{total_count} services healthy")
    
    if healthy_count < total_count:
        print("\nUnhealthy services:")
        for name, healthy, status, _ in results:
            if not healthy:
                print(f"  - {name}: {status}")
        sys.exit(1)
    
    sys.exit(0)


if __name__ == "__main__":
    main()
