# Deployment Guide

This directory contains Docker and Kubernetes deployment configurations for the Multi-Agent Workflow Automator.

## Prerequisites

- Docker 24+ and Docker Compose 2.0+
- Kubernetes 1.28+ cluster (for K8s deployment)
- kubectl configured with cluster access
- nginx-ingress controller (for K8s)

## Quick Start with Docker Compose

```bash
# From project root
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

## Kubernetes Deployment

### 1. Configure Secrets

Edit `kubernetes/secrets.yaml` with your base64-encoded credentials:

```bash
# Generate base64 values
echo -n "your-deepseek-api-key" | base64
```

### 2. Deploy All Resources

```bash
# Using Kustomize (recommended)
kubectl apply -k deployment/kubernetes/

# Or apply individually in order
kubectl apply -f deployment/kubernetes/namespace.yaml
kubectl apply -f deployment/kubernetes/persistent-volumes.yaml
kubectl apply -f deployment/kubernetes/secrets.yaml
kubectl apply -f deployment/kubernetes/configmap.yaml
kubectl apply -f deployment/kubernetes/postgres-deployment.yaml
kubectl apply -f deployment/kubernetes/redis-deployment.yaml
kubectl apply -f deployment/kubernetes/languagetool-deployment.yaml
kubectl apply -f deployment/kubernetes/backend-deployment.yaml
kubectl apply -f deployment/kubernetes/frontend-deployment.yaml
kubectl apply -f deployment/kubernetes/celery-deployment.yaml
kubectl apply -f deployment/kubernetes/ingress.yaml
```

### 3. Verify Deployment

```bash
# Check all pods are running
kubectl get pods -n workflow-automator

# Check services
kubectl get svc -n workflow-automator

# View logs
kubectl logs -f deployment/workflow-automator-backend -n workflow-automator
```

## Directory Structure

```
deployment/
├── docker/
│   ├── Dockerfile.backend     # Backend Python image
│   ├── Dockerfile.frontend    # Frontend React/nginx image
│   └── nginx.conf             # Nginx configuration
├── kubernetes/
│   ├── namespace.yaml         # Kubernetes namespace
│   ├── configmap.yaml         # Application configuration
│   ├── secrets.yaml           # Sensitive credentials
│   ├── persistent-volumes.yaml # Storage claims
│   ├── postgres-deployment.yaml # PostgreSQL database
│   ├── redis-deployment.yaml  # Redis cache
│   ├── languagetool-deployment.yaml # German grammar checker
│   ├── backend-deployment.yaml # FastAPI backend
│   ├── frontend-deployment.yaml # React frontend
│   ├── celery-deployment.yaml # Background workers
│   ├── ingress.yaml           # Ingress & NetworkPolicy
│   └── kustomization.yaml     # Kustomize config
└── README.md                  # This file
```

## GDPR Compliance

This deployment is designed for on-premise GDPR compliance:

- ✅ All data processing happens locally
- ✅ PostgreSQL and Redis store data on-premise
- ✅ LanguageTool runs locally for text processing
- ✅ Optional local LLM with Ollama (commented in docker-compose.yml)
- ✅ NetworkPolicy restricts external communication
- ✅ Audit logging enabled by default
- ✅ Data retention policies configurable

## Environment Variables

Key environment variables (set in configmap.yaml/secrets.yaml):

| Variable | Description | Default |
|----------|-------------|---------|
| ENVIRONMENT | Deployment environment | production |
| GDPR_MODE | Enable GDPR compliance features | true |
| AUDIT_LOGGING | Enable audit logs | true |
| LLM_PROVIDER | LLM provider (deepseek/openai/local) | deepseek |
| LOCAL_LLM_ENABLED | Use local Ollama LLM | false |
| QUALITY_THRESHOLD | Minimum quality score | 0.93 |
| MAX_ITERATIONS | Max refinement iterations | 4 |

## Scaling

The deployment includes HorizontalPodAutoscalers for:
- Backend API (2-10 replicas)
- Celery Workers (2-8 replicas)

Adjust scaling parameters in the respective deployment files.

## Monitoring

For production monitoring, consider adding:
- Prometheus + Grafana for metrics
- ELK/EFK stack for logging
- Jaeger for distributed tracing

## Troubleshooting

### Pods not starting
```bash
kubectl describe pod <pod-name> -n workflow-automator
kubectl logs <pod-name> -n workflow-automator --previous
```

### Database connection issues
```bash
kubectl exec -it deployment/postgres -n workflow-automator -- psql -U postgres
```

### Check ingress
```bash
kubectl describe ingress workflow-automator-ingress -n workflow-automator
```
