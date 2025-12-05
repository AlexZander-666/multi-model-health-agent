#!/usr/bin/env bash
# Tencent Cloud Deployment Script for Multi-Model Health Agent
# Usage: ./scripts/deploy_tencent.sh [--dry-run]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
DRY_RUN=false

if [[ "${1:-}" == "--dry-run" ]]; then
    DRY_RUN=true
    echo "[DRY-RUN MODE] No actual changes will be made"
fi

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"
}

error() {
    echo "[ERROR] $*" >&2
}

check_prerequisites() {
    log "Checking prerequisites..."
    
    local missing=()
    
    # Check Docker
    if ! command -v docker &>/dev/null; then
        missing+=("docker")
    fi
    
    # Check Docker Compose
    if ! docker compose version &>/dev/null; then
        missing+=("docker-compose")
    fi
    
    # Check Python
    if ! command -v python3 &>/dev/null; then
        missing+=("python3")
    fi
    
    # Check Git
    if ! command -v git &>/dev/null; then
        missing+=("git")
    fi
    
    if [[ ${#missing[@]} -gt 0 ]]; then
        error "Missing prerequisites: ${missing[*]}"
        error "Please install them before running this script."
        exit 1
    fi
    
    log "All prerequisites satisfied ✓"
}

check_nvidia() {
    log "Checking NVIDIA GPU support..."
    
    if command -v nvidia-smi &>/dev/null; then
        nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
        log "NVIDIA GPU detected ✓"
    else
        log "WARNING: nvidia-smi not found. GPU acceleration may not be available."
    fi
    
    if docker info 2>/dev/null | grep -q "nvidia"; then
        log "NVIDIA Container Toolkit detected ✓"
    else
        log "WARNING: NVIDIA Container Toolkit not detected."
        log "Install with: distribution=\$(. /etc/os-release;echo \$ID\$VERSION_ID)"
        log "             curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -"
        log "             curl -s -L https://nvidia.github.io/nvidia-docker/\$distribution/nvidia-docker.list | sudo tee /etc/apt/sources.list.d/nvidia-docker.list"
        log "             sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit"
        log "             sudo systemctl restart docker"
    fi
}

setup_environment() {
    log "Setting up environment..."
    
    cd "$REPO_ROOT"
    
    # Create .env if not exists
    if [[ ! -f .env ]]; then
        log "Creating .env from .env.example..."
        if [[ "$DRY_RUN" == false ]]; then
            cp .env.example .env
            log "Please edit .env to configure your environment"
        fi
    else
        log ".env already exists ✓"
    fi
    
    # Create necessary directories
    local dirs=("data/raw" "data/results" "logs" "models")
    for dir in "${dirs[@]}"; do
        if [[ ! -d "$dir" ]]; then
            log "Creating directory: $dir"
            if [[ "$DRY_RUN" == false ]]; then
                mkdir -p "$dir"
            fi
        fi
    done
    
    log "Environment setup complete ✓"
}

bootstrap_models() {
    log "Bootstrapping models..."
    
    cd "$REPO_ROOT"
    
    # Make scripts executable
    chmod +x scripts/*.sh 2>/dev/null || true
    
    if [[ "$DRY_RUN" == true ]]; then
        log "Running bootstrap in dry-run mode..."
        ./scripts/bootstrap_models.sh --dry-run
    else
        log "Running bootstrap (this may take a while)..."
        # Check license first
        ./scripts/bootstrap_models.sh --dry-run
        
        read -p "Proceed with model download? (y/N) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            ALLOW_COMMERCIAL=true ./scripts/bootstrap_models.sh
        else
            log "Skipping model download"
        fi
    fi
}

run_tests() {
    log "Running tests..."
    
    cd "$REPO_ROOT"
    
    if [[ "$DRY_RUN" == false ]]; then
        # Set inline mode for tests
        INLINE_SERVICES=true python3 -m pytest -q tests/
        log "Tests passed ✓"
    else
        log "[DRY-RUN] Would run: INLINE_SERVICES=true pytest -q tests/"
    fi
}

build_containers() {
    log "Building Docker containers..."
    
    cd "$REPO_ROOT"
    
    if [[ "$DRY_RUN" == false ]]; then
        docker compose build
        log "Containers built ✓"
    else
        log "[DRY-RUN] Would run: docker compose build"
    fi
}

start_services() {
    log "Starting services..."
    
    cd "$REPO_ROOT"
    
    if [[ "$DRY_RUN" == false ]]; then
        docker compose up -d
        log "Services started ✓"
        
        log "Waiting for services to be healthy..."
        sleep 10
        
        # Check health
        docker compose ps
        
        log ""
        log "=========================================="
        log "Deployment complete!"
        log "=========================================="
        log "Agent Core:  http://localhost:8000"
        log "Streamlit:   http://localhost:8501"
        log "OCR Service: http://localhost:8081"
        log "Gene Service: http://localhost:8082"
        log "Medical Service: http://localhost:8083"
        log "Intervention Service: http://localhost:8084"
        log "Dialogue Service: http://localhost:8085"
        log "=========================================="
        log ""
        log "To view logs: docker compose logs -f"
        log "To stop: docker compose down"
    else
        log "[DRY-RUN] Would run: docker compose up -d"
    fi
}

print_summary() {
    log ""
    log "=========================================="
    log "Deployment Checklist"
    log "=========================================="
    log "1. [✓] Prerequisites checked"
    log "2. [✓] Environment configured"
    log "3. [?] Models bootstrapped (check logs/model_audit.jsonl)"
    log "4. [?] Tests passed"
    log "5. [?] Containers built"
    log "6. [?] Services started"
    log ""
    log "Next steps:"
    log "  - Visit http://localhost:8501 for Streamlit UI"
    log "  - Check logs: tail -f logs/*.jsonl"
    log "  - Run metrics: python scripts/metrics_snapshot.py"
    log "=========================================="
}

main() {
    log "Starting Tencent Cloud deployment..."
    log "Repository: $REPO_ROOT"
    
    check_prerequisites
    check_nvidia
    setup_environment
    
    if [[ "$DRY_RUN" == false ]]; then
        bootstrap_models
        run_tests
        build_containers
        start_services
    fi
    
    print_summary
}

main "$@"
