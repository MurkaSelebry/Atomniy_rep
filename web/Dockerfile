# Optimized multi-stage build for Java Spring Boot + Python
FROM gradle:8.9-jdk21 AS builder
WORKDIR /app

# Copy Gradle files first for better caching
COPY build.gradle settings.gradle gradlew ./
COPY gradle/ gradle/

# Download dependencies (this layer will be cached)
RUN gradle dependencies --no-daemon

# Copy source and build
COPY src/ src/
RUN gradle clean build -x test --no-daemon

# Python + Java runtime stage
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y \
    openjdk-21-jdk \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Set JAVA_HOME
ENV JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
ENV PATH=$JAVA_HOME/bin:$PATH

WORKDIR /app

# Copy Python requirements and install dependencies
COPY python/requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy Python scripts
COPY python/ python/

# Copy built Java application from previous stage
COPY --from=builder /app/build/libs/*.jar app.jar

# Create necessary directories
RUN mkdir -p uploads outputs visuals/images qasm_circuits

# Create non-root user
RUN groupadd -r spring && useradd -r -g spring spring

# Set proper permissions for directories
RUN chown -R spring:spring /app && \
    chmod -R 755 /app && \
    chmod -R 777 /app/uploads /app/outputs /app/visuals /app/qasm_circuits

USER spring

# Expose port
EXPOSE 8080

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/ || exit 1

# Run the application
ENTRYPOINT ["java", "-jar", "app.jar"]