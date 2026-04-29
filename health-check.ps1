#!/bin/bash
echo "📊 AI Comm OS Health Check"
echo "=========================="
curl -s http://localhost:8000/health
curl -s http://localhost:8001/health
docker-compose ps
