package com.quant.client;

import com.fasterxml.jackson.databind.ObjectMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import java.util.Base64;
import org.springframework.web.client.RestTemplate;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.HashMap;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class QuantumClient {
    private final RestTemplate restTemplate;
    private final ObjectMapper objectMapper;
    
    @Value("${quantum.api.base-url}")
    private String baseUrl;
    
    @Value("${quantum.api.username}")
    private String username;
    
    @Value("${quantum.api.password}")
    private String password;
    
    /**
     * Выполняет квантовые вычисления на основе JSON файла, сгенерированного скриптами
     * @param jsonFilePath путь к JSON файлу с квантовой схемой
     * @return результат выполнения квантового алгоритма
     */
    public QuantumResult executeQuantumAlgorithm(String jsonFilePath) {
        try {
            // Читаем JSON файл
            Path jsonFile = Paths.get(jsonFilePath);
            if (!Files.exists(jsonFile)) {
                return QuantumResult.error("JSON файл не найден: " + jsonFilePath);
            }
            
            String jsonContent = Files.readString(jsonFile);
            Map<String, Object> payload = objectMapper.readValue(jsonContent, Map.class);
            
            // Логирование для отладки
            System.out.println("Quantum API Request - URL: " + baseUrl);
            System.out.println("Quantum API Request - Payload size: " + payload.size() + " keys");
            
            // Создаем заголовки с Basic Auth
            HttpHeaders headers = createHeaders();
            
            // Логируем тело запроса (превью до 2KB)
            try {
                String bodyPreview = objectMapper.writerWithDefaultPrettyPrinter().writeValueAsString(payload);
                if (bodyPreview.length() > 2048) bodyPreview = bodyPreview.substring(0, 2048) + "...";
                System.out.println("Quantum API Request Body (preview):\n" + bodyPreview);
            } catch (Exception ignore) {}
            // Создаем HTTP entity
            HttpEntity<Map<String, Object>> entity = new HttpEntity<>(payload, headers);
            
            // Выполняем POST запрос
            ResponseEntity<Map> response = restTemplate.postForEntity(baseUrl, entity, Map.class);
            System.out.println("Quantum API Response - Status: " + response.getStatusCode());
            
            return parseResponse(response.getBody());
            
        } catch (org.springframework.web.client.HttpClientErrorException.Unauthorized e) {
            String body = e.getResponseBodyAsString();
            return QuantumResult.error("401 Unauthorized: " + (body != null && !body.isEmpty() ? body : "no body"));
        } catch (org.springframework.web.client.HttpClientErrorException e) {
            String body = e.getResponseBodyAsString();
            return QuantumResult.error(e.getStatusCode() + ": " + (body != null && !body.isEmpty() ? body : e.getMessage()));
        } catch (Exception e) {
            return QuantumResult.error("Ошибка при выполнении квантового алгоритма: " + e.getMessage());
        }
    }
    
    /**
     * Выполняет квантовые вычисления с готовым JSON payload
     * @param payload JSON payload с квантовой схемой
     * @return результат выполнения квантового алгоритма
     */
    public QuantumResult executeQuantumAlgorithm(Map<String, Object> payload) {
        try {
            // Логирование для отладки
            System.out.println("Quantum API Request - URL: " + baseUrl);
            System.out.println("Quantum API Request - Payload size: " + payload.size() + " keys");
            
            // Создаем заголовки с Basic Auth
            HttpHeaders headers = createHeaders();
            
            // Логируем тело запроса (превью до 2KB)
            try {
                String bodyPreview = objectMapper.writerWithDefaultPrettyPrinter().writeValueAsString(payload);
                if (bodyPreview.length() > 2048) bodyPreview = bodyPreview.substring(0, 2048) + "...";
                System.out.println("Quantum API Request Body (preview):\n" + bodyPreview);
            } catch (Exception ignore) {}
            // Создаем HTTP entity
            HttpEntity<Map<String, Object>> entity = new HttpEntity<>(payload, headers);
            
            // Выполняем POST запрос
            ResponseEntity<Map> response = restTemplate.postForEntity(baseUrl, entity, Map.class);
            System.out.println("Quantum API Response - Status: " + response.getStatusCode());
            
            return parseResponse(response.getBody());
            
        } catch (org.springframework.web.client.HttpClientErrorException.Unauthorized e) {
            String body = e.getResponseBodyAsString();
            return QuantumResult.error("401 Unauthorized: " + (body != null && !body.isEmpty() ? body : "no body"));
        } catch (org.springframework.web.client.HttpClientErrorException e) {
            String body = e.getResponseBodyAsString();
            return QuantumResult.error(e.getStatusCode() + ": " + (body != null && !body.isEmpty() ? body : e.getMessage()));
        } catch (Exception e) {
            return QuantumResult.error("Ошибка при выполнении квантового алгоритма: " + e.getMessage());
        }
    }
    
    /**
     * Создает заголовки с Basic Authentication
     */
    private HttpHeaders createHeaders() {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
        
        // Логирование для отладки
        System.out.println("Quantum API Auth - Username: " + username);
        System.out.println("Quantum API Auth - Password length: " + (password != null ? password.length() : "null"));
        
        // Basic Auth
        if (username != null && !username.isEmpty() && password != null && !password.isEmpty()) {
            String credentials = username + ":" + password;
            String encodedCredentials = Base64.getEncoder().encodeToString(credentials.getBytes());
            headers.set("Authorization", "Basic " + encodedCredentials);
            System.out.println("Quantum API Auth - Authorization header set");
        } else {
            System.out.println("Quantum API Auth - Missing credentials, no auth header set");
        }
        
        return headers;
    }
    
    /**
     * Парсит ответ от API согласно документации
     */
    private QuantumResult parseResponse(Map<String, Object> responseBody) {
        if (responseBody == null) {
            return QuantumResult.error("Пустой ответ от API");
        }
        
        // Проверяем на ошибку авторизации
        if (responseBody.containsKey("message") && "Not authenticated".equals(responseBody.get("message"))) {
            return QuantumResult.error("Ошибка авторизации: " + responseBody.get("message"));
        }
        
        // Проверяем на отправку результатов по почте
        if (responseBody.containsKey("status") && "email".equals(responseBody.get("status"))) {
            return QuantumResult.email(String.valueOf(responseBody.get("text")));
        }
        
        // Проверяем на ошибку вычислений
        if (responseBody.containsKey("status") && Boolean.FALSE.equals(responseBody.get("status"))) {
            return QuantumResult.error("Ошибка вычислений: " + responseBody.get("error"));
        }
        
        // Проверяем на успех вычислений
        if (responseBody.containsKey("status") && Boolean.TRUE.equals(responseBody.get("status"))) {
            @SuppressWarnings("unchecked")
            Map<String, Object> data = (Map<String, Object>) responseBody.get("data");
            return QuantumResult.success(data);
        }
        
        return QuantumResult.error("Неизвестный формат ответа: " + responseBody);
    }
    
    /**
     * Класс для представления результата квантовых вычислений
     */
    public static class QuantumResult {
        private final boolean success;
        private final String message;
        private final Map<String, Object> data;
        private final boolean isEmail;
        
        private QuantumResult(boolean success, String message, Map<String, Object> data, boolean isEmail) {
            this.success = success;
            this.message = message;
            this.data = data;
            this.isEmail = isEmail;
        }
        
        public static QuantumResult success(Map<String, Object> data) {
            return new QuantumResult(true, "Успешное выполнение", data, false);
        }
        
        public static QuantumResult error(String message) {
            return new QuantumResult(false, message, null, false);
        }
        
        public static QuantumResult email(String message) {
            return new QuantumResult(false, message, null, true);
        }
        
        // Getters
        public boolean isSuccess() { return success; }
        public String getMessage() { return message; }
        public Map<String, Object> getData() { return data; }
        public boolean isEmail() { return isEmail; }
        
        @Override
        public String toString() {
            return "QuantumResult{" +
                    "success=" + success +
                    ", message='" + message + '\'' +
                    ", data=" + data +
                    ", isEmail=" + isEmail +
                    '}';
        }
    }
}
