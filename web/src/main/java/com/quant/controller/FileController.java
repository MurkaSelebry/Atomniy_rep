package com.quant.controller;


import com.quant.client.QuantumClient;
import com.quant.service.ProcessService;
import org.springframework.core.io.Resource;
import org.springframework.http.*;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.nio.file.*;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Controller
public class FileController {

    private final ProcessService processService;
    private final QuantumClient quantumClient;
    private final Path uploadsDir = Paths.get("uploads");

    // Инициализация папок при создании контроллера
    public FileController(ProcessService processService, QuantumClient quantumClient) {
        this.processService = processService;
        this.quantumClient = quantumClient;
        try {
            Files.createDirectories(uploadsDir);
            Files.createDirectories(Paths.get("visuals"));
            Files.createDirectories(Paths.get("visuals/images"));
            Files.createDirectories(Paths.get("outputs"));
            Files.createDirectories(Paths.get("qasm_circuits"));
        } catch (IOException e) {
            throw new RuntimeException("Failed to create directories", e);
        }
    }

    // Простая страница загрузки (можно перенаправить на index)
    @GetMapping("/")
    public String index() {
        return "index";
    }

    // Приём файла — сохраняем и редиректим на страницу logs
    @PostMapping("/upload")
    public String handleFileUpload(@RequestParam(value = "file", required = false) MultipartFile file,
                                   @RequestParam(value = "file1", required = false) MultipartFile file1,
                                   @RequestParam(value = "file2", required = false) MultipartFile file2,
                                   @RequestParam(value = "fileType", defaultValue = "csv") String fileType,
                                   Model model) {
        try {
            String filename;
            MultipartFile fileToProcess = null;
            
            if ("npy".equals(fileType)) {
                // Обработка NPY файлов
                if (file1 == null || file1.isEmpty() || file2 == null || file2.isEmpty()) {
                    model.addAttribute("error", "Необходимо загрузить два NPY файла");
                    return "index";
                }
                
                System.out.println("Processing NPY files:");
                System.out.println("File1: " + file1.getOriginalFilename() + " (" + file1.getSize() + " bytes)");
                System.out.println("File2: " + file2.getOriginalFilename() + " (" + file2.getSize() + " bytes)");
                
                // Сохраняем NPY файлы
                String filename1 = StringUtils.cleanPath(file1.getOriginalFilename());
                String filename2 = StringUtils.cleanPath(file2.getOriginalFilename());
                
                if (filename1.contains("..") || filename1.isEmpty() || filename2.contains("..") || filename2.isEmpty()) {
                    model.addAttribute("error", "Неверные имена файлов");
                    return "index";
                }
                
                // Сохраняем оба NPY файла
                Path dest1 = uploadsDir.resolve(filename1);
                Path dest2 = uploadsDir.resolve(filename2);
                
                try (InputStream inputStream1 = file1.getInputStream();
                     OutputStream outputStream1 = Files.newOutputStream(dest1);
                     InputStream inputStream2 = file2.getInputStream();
                     OutputStream outputStream2 = Files.newOutputStream(dest2)) {
                    
                    byte[] buffer = new byte[8192];
                    int bytesRead;
                    
                    // Сохраняем первый файл
                    while ((bytesRead = inputStream1.read(buffer)) != -1) {
                        outputStream1.write(buffer, 0, bytesRead);
                    }
                    outputStream1.flush();
                    
                    // Сохраняем второй файл
                    while ((bytesRead = inputStream2.read(buffer)) != -1) {
                        outputStream2.write(buffer, 0, bytesRead);
                    }
                    outputStream2.flush();
                    
                    System.out.println("NPY files saved successfully");
                }
                
                // Конвертируем NPY в CSV
                filename = convertNpyToCsv(dest1, dest2);
                if (filename == null) {
                    model.addAttribute("error", "Ошибка конвертации NPY файлов в CSV");
                    return "index";
                }
                
            } else {
                // Обработка CSV файла
                if (file == null || file.isEmpty()) {
                    model.addAttribute("error", "Нет файла");
                    return "index";
                }
                
                System.out.println("File size: " + file.getSize() + " bytes");
                System.out.println("File content type: " + file.getContentType());
                
                String originalFilename = file.getOriginalFilename();
                filename = StringUtils.cleanPath(originalFilename);
                
                // Логируем для отладки
                System.out.println("Original filename: " + originalFilename);
                System.out.println("Cleaned filename: " + filename);
                
                if (filename.contains("..") || filename.isEmpty()) {
                    model.addAttribute("error", "Неверное имя файла: " + originalFilename);
                    return "index";
                }
                
                fileToProcess = file;
            }
            
            // Убеждаемся, что папки существуют
            Files.createDirectories(uploadsDir);
            Files.createDirectories(Paths.get("visuals"));
            Files.createDirectories(Paths.get("visuals/images"));
            Files.createDirectories(Paths.get("outputs"));
            Files.createDirectories(Paths.get("qasm_circuits"));
            
            // Устанавливаем права доступа для папок
            try {
                Files.setPosixFilePermissions(uploadsDir, java.util.EnumSet.of(
                    java.nio.file.attribute.PosixFilePermission.OWNER_READ,
                    java.nio.file.attribute.PosixFilePermission.OWNER_WRITE,
                    java.nio.file.attribute.PosixFilePermission.OWNER_EXECUTE,
                    java.nio.file.attribute.PosixFilePermission.GROUP_READ,
                    java.nio.file.attribute.PosixFilePermission.GROUP_WRITE,
                    java.nio.file.attribute.PosixFilePermission.GROUP_EXECUTE,
                    java.nio.file.attribute.PosixFilePermission.OTHERS_READ,
                    java.nio.file.attribute.PosixFilePermission.OTHERS_WRITE,
                    java.nio.file.attribute.PosixFilePermission.OTHERS_EXECUTE
                ));
            } catch (Exception e) {
                System.out.println("Could not set permissions: " + e.getMessage());
            }
            
            // Проверяем права доступа к папке uploads
            System.out.println("Uploads directory permissions: " + Files.getPosixFilePermissions(uploadsDir));
            System.out.println("Can write to uploads directory: " + Files.isWritable(uploadsDir));
            
            // Сохраняем CSV файл (если не NPY)
            if (!"npy".equals(fileType)) {
                Path dest = uploadsDir.resolve(filename);
                System.out.println("Saving file to: " + dest.toAbsolutePath());
                
                // Альтернативный способ сохранения файла
                try (InputStream inputStream = fileToProcess.getInputStream();
                     OutputStream outputStream = Files.newOutputStream(dest)) {
                    
                    byte[] buffer = new byte[8192];
                    int bytesRead;
                    while ((bytesRead = inputStream.read(buffer)) != -1) {
                        outputStream.write(buffer, 0, bytesRead);
                    }
                    outputStream.flush();
                    
                    System.out.println("File saved using InputStream/OutputStream");
                } catch (Exception e) {
                    System.out.println("Error saving file: " + e.getMessage());
                    e.printStackTrace();
                    model.addAttribute("error", "Ошибка при сохранении файла: " + e.getMessage());
                    return "index";
                }

                // Проверяем, что файл действительно сохранился
                if (!Files.exists(dest)) {
                    model.addAttribute("error", "Файл не был сохранен: " + dest.toAbsolutePath());
                    return "index";
                }
                
                System.out.println("File saved successfully: " + dest.toAbsolutePath());
                System.out.println("File size: " + Files.size(dest) + " bytes");
            }

            // Передаём имя в модель, чтобы logs.html мог подключиться
            model.addAttribute("uploadedFile", filename);
            return "redirect:/logs?file=" + filename;
        } catch (IOException e) {
            model.addAttribute("error", "Ошибка при загрузке файла: " + e.getMessage());
            return "index";
        }
    }

    // Страница логов + слайдшоу
    @GetMapping("/logs")
    public String logs(@RequestParam("file") String file, Model model) {
        model.addAttribute("uploadedFile", file);
        return "logs";
    }

    // SSE endpoint — начнёт процессы и будет стримить логи
    @GetMapping(value = "/stream-logs", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    public SseEmitter streamLogs(@RequestParam("file") String file) {
        try {
            // Убеждаемся, что папки существуют
            Files.createDirectories(uploadsDir);
            Files.createDirectories(Paths.get("visuals"));
            Files.createDirectories(Paths.get("visuals/images"));
            Files.createDirectories(Paths.get("outputs"));
            Files.createDirectories(Paths.get("qasm_circuits"));
            
            Path path = uploadsDir.resolve(file);
            System.out.println("Looking for file: " + file + " at path: " + path.toAbsolutePath());
            System.out.println("Uploads directory exists: " + Files.exists(uploadsDir));
            System.out.println("Uploads directory contents: " + java.util.Arrays.toString(uploadsDir.toFile().list()));
            
            if (!Files.exists(path)) {
                SseEmitter e = new SseEmitter(0L);
                try { 
                    e.send(SseEmitter.event().name("error").data("Uploaded file not found: " + file + " at path: " + path.toAbsolutePath())); 
                } catch (IOException ignored) {}
                e.complete();
                return e;
            }
            return processService.startProcessingAndVisualizing(path);
        } catch (Exception e) {
            SseEmitter emitter = new SseEmitter(0L);
            try {
                emitter.send(SseEmitter.event().name("error").data("Error starting processing: " + e.getMessage()));
            } catch (IOException ignored) {}
            emitter.complete();
            return emitter;
        }
    }

    // Список изображений (JSON)
    @GetMapping("/images/list")
    @ResponseBody
    public List<String> imagesList() {
        try {
            // Убеждаемся, что папка существует
            Files.createDirectories(Paths.get("visuals/images"));
            return processService.listImages();
        } catch (IOException e) {
            return List.of(); // Возвращаем пустой список при ошибке
        }
    }

    // Отдача конкретного изображения
    @GetMapping("/images/{name:.+}")
    public ResponseEntity<Resource> getImage(@PathVariable String name) {
        try {
            // Убеждаемся, что папка существует
            Files.createDirectories(Paths.get("visuals/images"));
            Resource res = processService.getImageResource(name);
            if (!res.exists()) return ResponseEntity.notFound().build();
            MediaType mediaType = MediaType.IMAGE_PNG;
            if (name.endsWith(".jpg") || name.endsWith(".jpeg")) mediaType = MediaType.IMAGE_JPEG;
            if (name.endsWith(".svg")) mediaType = MediaType.valueOf("image/svg+xml");
            return ResponseEntity.ok()
                    .contentType(mediaType)
                    .body(res);
        } catch (Exception e) {
            return ResponseEntity.notFound().build();
        }
    }

    // Отдача output файлов (скачивание ответов/метрик)
    @GetMapping("/outputs/{name:.+}")
    public ResponseEntity<Resource> getOutput(@PathVariable String name) {
        try {
            // Убеждаемся, что папка существует
            Files.createDirectories(Paths.get("outputs"));
            Resource res = processService.getOutputResource(name);
            if (!res.exists()) return ResponseEntity.notFound().build();
            return ResponseEntity.ok()
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"" + res.getFilename() + "\"")
                    .body(res);
        } catch (Exception e) {
            return ResponseEntity.notFound().build();
        }
    }

    // Скачивание QASM/JSON/CSV отдельных типов
    @GetMapping("/download/qasm")
    @ResponseBody
    public ResponseEntity<Resource> downloadQasm(@RequestParam("graphId") String graphId,
                                                 @RequestParam(value = "qasmFile", required = false) String qasmFile) {
        try {
            // Используем одинаковую нумерацию: граф на сайте = граф в контейнере
            int containerGraphId = Integer.parseInt(graphId);
            Path baseDir = Paths.get("python/QSheme/qasm_circuits/graph_" + containerGraphId);
            
            Path file;
            if (qasmFile != null && !qasmFile.isEmpty()) {
                file = Files.walk(baseDir)
                        .filter(Files::isRegularFile)
                        .filter(p -> p.getFileName().toString().equals(qasmFile))
                        .findFirst().orElse(null);
            } else {
                file = Files.walk(baseDir)
                        .filter(Files::isRegularFile)
                        .filter(p -> p.toString().endsWith(".qasm"))
                        .findFirst().orElse(null);
            }
            if (file == null) return ResponseEntity.notFound().build();
            org.springframework.core.io.PathResource res = new org.springframework.core.io.PathResource(file);
            return ResponseEntity.ok()
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"" + file.getFileName().toString() + "\"")
                    .body(res);
        } catch (NumberFormatException e) {
            return ResponseEntity.badRequest().build();
        } catch (IOException e) {
            return ResponseEntity.notFound().build();
        }
    }

    @GetMapping("/download/json")
    @ResponseBody
    public ResponseEntity<Resource> downloadJson(@RequestParam("graphId") String graphId,
                                                 @RequestParam(value = "qasmFile", required = false) String qasmFile) {
        try {
            Path json;
            if (qasmFile != null && !qasmFile.isEmpty()) {
                json = convertSelectedQasmFileToJson(graphId, qasmFile);
            } else {
                json = findQSchemeJsonFile(graphId);
            }
            if (json == null || !Files.exists(json)) return ResponseEntity.notFound().build();
            org.springframework.core.io.PathResource res = new org.springframework.core.io.PathResource(json);
            return ResponseEntity.ok()
                    .contentType(MediaType.APPLICATION_JSON)
                    .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"" + json.getFileName().toString() + "\"")
                    .body(res);
        } catch (Exception e) {
            return ResponseEntity.notFound().build();
        }
    }

    // Архивирование всех результатов: CSV, метрики, QASM и JSON
    @GetMapping("/download/archive")
    @ResponseBody
    public ResponseEntity<byte[]> downloadArchive() {
        try (java.io.ByteArrayOutputStream baos = new java.io.ByteArrayOutputStream();
             java.util.zip.ZipOutputStream zos = new java.util.zip.ZipOutputStream(baos)) {
            // Добавляем outputs/*.csv, *.json
            Path outputs = Paths.get("outputs");
            if (Files.exists(outputs)) {
                Files.walk(outputs)
                        .filter(Files::isRegularFile)
                        .forEach(p -> addToZip(zos, p, outputs.relativize(p).toString()));
            }
            // Добавляем QASM файлы из правильной структуры папок
            Path qasmCircuits = Paths.get("python/QSheme/qasm_circuits");
            if (Files.exists(qasmCircuits)) {
                Files.walk(qasmCircuits)
                        .filter(Files::isRegularFile)
                        .filter(p -> p.toString().endsWith(".qasm"))
                        .forEach(p -> addToZip(zos, p, qasmCircuits.relativize(p).toString()));
            }
            // Добавляем JSON файлы из QSheme
            Path qsheme = Paths.get("python/QSheme");
            if (Files.exists(qsheme)) {
                Files.walk(qsheme)
                        .filter(Files::isRegularFile)
                        .filter(p -> p.toString().endsWith(".json"))
                        .forEach(p -> addToZip(zos, p, qsheme.relativize(p).toString()));
            }
            zos.finish();
            return ResponseEntity.ok()
                    .header(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=results.zip")
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .body(baos.toByteArray());
        } catch (IOException e) {
            return ResponseEntity.status(500).body(null);
        }
    }

    private void addToZip(java.util.zip.ZipOutputStream zos, Path file, String entryName) {
        try {
            java.util.zip.ZipEntry entry = new java.util.zip.ZipEntry(entryName);
            zos.putNextEntry(entry);
            Files.copy(file, zos);
            zos.closeEntry();
        } catch (IOException ignored) {}
    }

    // API для визуализации графа
    @PostMapping("/api/visualize-graph")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> visualizeGraph(@RequestBody Map<String, String> request) {
        try {
            String graphId = request.get("graphId");
            String driverId = request.get("driverId");
            
            if (graphId == null || driverId == null) {
                Map<String, Object> response = new HashMap<>();
                response.put("success", false);
                response.put("message", "Необходимо указать graphId и driverId");
                return ResponseEntity.badRequest().body(response);
            }
            
            // Убеждаемся, что папки существуют
            Files.createDirectories(Paths.get("visuals"));
            Files.createDirectories(Paths.get("visuals/images"));
            
            // Ищем последний загруженный файл в uploads
            Path inputFile = findLatestUploadedFile();
            if (inputFile == null) {
                Map<String, Object> response = new HashMap<>();
                response.put("success", false);
                response.put("message", "Не найден загруженный файл");
                return ResponseEntity.badRequest().body(response);
            }
            
            // Ищем последний сгенерированный файл результатов
            Path resultsFile = findLatestResultsFile();
            if (resultsFile == null) {
                Map<String, Object> response = new HashMap<>();
                response.put("success", false);
                response.put("message", "Не найден файл с результатами");
                return ResponseEntity.badRequest().body(response);
            }
            
            // Конвертируем 0-based ID в 1-based для скрипта визуализации
            int frontendGraphId = Integer.parseInt(graphId);
            int scriptGraphId = frontendGraphId + 1; // Конвертируем 0-based в 1-based
            
            System.out.println("=== Visualization Debug ===");
            System.out.println("Frontend graphId: " + graphId + " (0-based)");
            System.out.println("Script graphId: " + scriptGraphId + " (1-based)");
            System.out.println("Driver ID: " + driverId);
            System.out.println("Input file: " + inputFile.toAbsolutePath());
            System.out.println("Results file: " + resultsFile.toAbsolutePath());
            
            // Генерируем имя выходного файла
            String outputFileName = "graph_" + graphId + "_" + driverId + ".png";
            Path outputFile = Paths.get("visuals/images").resolve(outputFileName);
            
            // Запускаем скрипт визуализации с конвертированным ID
            ProcessBuilder visualPb = new ProcessBuilder(
                "python3", 
                "python/visualize_route.py",
                String.valueOf(scriptGraphId), // Используем 1-based ID для скрипта
                driverId,
                inputFile.toAbsolutePath().toString(),
                resultsFile.toAbsolutePath().toString(),
                outputFile.toAbsolutePath().toString()
            );
            
            System.out.println("Executing command: " + String.join(" ", visualPb.command()));
            visualPb.redirectErrorStream(true);
            Process visualizer = visualPb.start();
            
            // Читаем вывод скрипта для диагностики
            StringBuilder output = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(visualizer.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null) {
                    output.append(line).append("\n");
                }
            }
            
            // Ждем завершения
            int exitCode = visualizer.waitFor();
            
            Map<String, Object> response = new HashMap<>();
            if (exitCode == 0 && Files.exists(outputFile)) {
                response.put("success", true);
                response.put("message", "Граф успешно визуализирован");
                response.put("graphId", graphId);
                response.put("driverId", driverId);
                response.put("imagePath", "/images/" + outputFileName);
                response.put("output", output.toString());
            } else {
                response.put("success", false);
                response.put("message", "Ошибка при визуализации графа: " + output.toString());
                response.put("exitCode", exitCode);
                response.put("output", output.toString());
            }
            
            return ResponseEntity.ok(response);
        } catch (Exception e) {
            Map<String, Object> response = new HashMap<>();
            response.put("success", false);
            response.put("message", "Ошибка: " + e.getMessage());
            return ResponseEntity.status(500).body(response);
        }
    }

    // API для получения списка графов и водителей
    @GetMapping("/api/graphs-drivers")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> getGraphsAndDrivers() {
        try {
            // Ищем последний файл результатов
            Path resultsFile = findLatestResultsFile();
            if (resultsFile == null) {
                Map<String, Object> response = new HashMap<>();
                response.put("success", false);
                response.put("message", "Файл результатов не найден");
                return ResponseEntity.badRequest().body(response);
            }
            
            // Читаем CSV файл и извлекаем уникальные графы и водителей
            Map<Integer, List<Integer>> graphDrivers = new HashMap<>();
            
            try (BufferedReader br = Files.newBufferedReader(resultsFile)) {
                String line = br.readLine(); // Пропускаем заголовок
                while ((line = br.readLine()) != null) {
                    String[] parts = line.split(",");
                    if (parts.length >= 3) {
                        try {
                            int csvGraphId = Integer.parseInt(parts[0].trim());
                            int driverId = Integer.parseInt(parts[1].trim());
                            
                            // Конвертируем 1-based ID из CSV в 0-based для фронтенда
                            int frontendGraphId = csvGraphId - 1;
                            
                            graphDrivers.computeIfAbsent(frontendGraphId, k -> new ArrayList<>()).add(driverId);
                        } catch (NumberFormatException e) {
                            // Пропускаем некорректные строки
                        }
                    }
                }
            }
            
            // Убираем дубликаты водителей для каждого графа
            for (Map.Entry<Integer, List<Integer>> entry : graphDrivers.entrySet()) {
                entry.setValue(entry.getValue().stream().distinct().sorted().collect(java.util.stream.Collectors.toList()));
            }
            
            Map<String, Object> response = new HashMap<>();
            response.put("success", true);
            response.put("graphs", graphDrivers);
            response.put("totalGraphs", graphDrivers.size());
            
            return ResponseEntity.ok(response);
        } catch (Exception e) {
            Map<String, Object> response = new HashMap<>();
            response.put("success", false);
            response.put("message", "Ошибка при чтении файла результатов: " + e.getMessage());
            return ResponseEntity.status(500).body(response);
        }
    }

    // API для получения реальных метрик
    @GetMapping("/api/real-metrics")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> getRealMetrics() {
        try {
            // Ищем файлы метрик
            Path metricsFile1 = findLatestMetricsFile("metrics_quantum.csv");
            Path metricsFile2 = findLatestMetricsFile("metrics_quantum2.csv");
            
            Map<String, Object> metrics = new HashMap<>();
            
            if (metricsFile1 != null) {
                metrics.putAll(parseMetricsFile(metricsFile1, "quantum1"));
            }
            
            if (metricsFile2 != null) {
                metrics.putAll(parseMetricsFile(metricsFile2, "quantum2"));
            }
            
            // Добавляем общую информацию
            metrics.put("totalGraphs", countGraphs());
            metrics.put("totalDrivers", countDrivers());
            
            // Рассчитываем время выполнения
            long totalProcessingTime = calculateTotalProcessingTime();
            int totalGraphs = countGraphs();
            long averageTime = totalGraphs > 0 ? totalProcessingTime / totalGraphs : 0;
            
            metrics.put("processingTime", totalProcessingTime);
            metrics.put("averageTime", averageTime);
            metrics.put("quantumEfficiency", calculateQuantumEfficiency());
            
            Map<String, Object> response = new HashMap<>();
            response.put("success", true);
            response.put("metrics", metrics);
            
            return ResponseEntity.ok(response);
        } catch (Exception e) {
            Map<String, Object> response = new HashMap<>();
            response.put("success", false);
            response.put("message", "Ошибка при получении метрик: " + e.getMessage());
            return ResponseEntity.status(500).body(response);
        }
    }

    // API для расчета стоимости проезда
    @GetMapping("/api/calculate-cost")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> calculateCost() {
        try {
            // Ищем файлы
            Path routesFile = findLatestResultsFile();
            Path inputFile = findLatestUploadedFile();
            
            if (routesFile == null || inputFile == null) {
                Map<String, Object> response = new HashMap<>();
                response.put("success", false);
                response.put("message", "Не найдены необходимые файлы");
                return ResponseEntity.badRequest().body(response);
            }
            
            // Создаем выходной файл для стоимости
            String outputFileName = "cost_" + System.currentTimeMillis() + ".csv";
            Path outputFile = Paths.get("outputs").resolve(outputFileName);
            
            // Запускаем скрипт расчета стоимости
            ProcessBuilder costPb = new ProcessBuilder(
                "python3", 
                "python/total_cost_calculate.py",
                routesFile.toAbsolutePath().toString(),
                inputFile.toAbsolutePath().toString(),
                outputFile.toAbsolutePath().toString()
            );
            costPb.redirectErrorStream(true);
            Process costProcess = costPb.start();
            
            // Читаем вывод скрипта
            StringBuilder output = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(costProcess.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null) {
                    output.append(line).append("\n");
                }
            }
            
            // Ждем завершения
            int exitCode = costProcess.waitFor();
            
            Map<String, Object> response = new HashMap<>();
            if (exitCode == 0 && Files.exists(outputFile)) {
                // Читаем результат из файла
                String totalCost = readTotalCostFromFile(outputFile);
                
                response.put("success", true);
                response.put("totalCost", totalCost);
                response.put("outputFile", outputFileName);
                response.put("output", output.toString());
            } else {
                response.put("success", false);
                response.put("message", "Ошибка при расчете стоимости: " + output.toString());
                response.put("exitCode", exitCode);
            }
            
            return ResponseEntity.ok(response);
        } catch (Exception e) {
            Map<String, Object> response = new HashMap<>();
            response.put("success", false);
            response.put("message", "Ошибка: " + e.getMessage());
            return ResponseEntity.status(500).body(response);
        }
    }

    // API для запуска квантового алгоритма
    @PostMapping("/api/run-quantum")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> runQuantumAlgorithm(@RequestBody Map<String, Object> request) {
        try {
            // Убеждаемся, что папки существуют
            Files.createDirectories(Paths.get("outputs"));
            Files.createDirectories(Paths.get("visuals"));
            Files.createDirectories(Paths.get("visuals/images"));
            Files.createDirectories(Paths.get("python/QSheme"));
            
            // Получаем graphId и qasmFile из запроса
            String graphId = (String) request.get("graphId");
            String qasmFile = (String) request.get("qasmFile");
            if (graphId == null || graphId.isEmpty()) {
                Map<String, Object> response = new HashMap<>();
                response.put("success", false);
                response.put("message", "Не указан ID графа");
                return ResponseEntity.badRequest().body(response);
            }
            if (qasmFile == null || qasmFile.isEmpty()) {
                Map<String, Object> response = new HashMap<>();
                response.put("success", false);
                response.put("message", "Не выбран QASM файл");
                return ResponseEntity.badRequest().body(response);
            }

            // Конвертируем выбранный QASM файл в JSON
            Path jsonFile = convertSelectedQasmFileToJson(graphId, qasmFile);
            if (jsonFile == null) {
                Map<String, Object> response = new HashMap<>();
                response.put("success", false);
                response.put("message", "Не удалось найти или сконвертировать выбранный QASM файл");
                return ResponseEntity.status(500).body(response);
            }
            
            System.out.println("Found QScheme JSON file: " + jsonFile.toString());
            
            // Выполняем квантовый алгоритм
            QuantumClient.QuantumResult result = quantumClient.executeQuantumAlgorithm(jsonFile.toString());
            
            Map<String, Object> response = new HashMap<>();
            if (result.isSuccess()) {
                response.put("success", true);
                response.put("message", "Квантовый алгоритм выполнен успешно");
                response.put("data", result.getData());
                response.put("status", "completed");
            } else if (result.isEmail()) {
                response.put("success", true);
                response.put("message", result.getMessage());
                response.put("status", "email");
            } else {
                response.put("success", false);
                response.put("message", result.getMessage());
                response.put("status", "error");
            }
            
            return ResponseEntity.ok(response);
        } catch (Exception e) {
            Map<String, Object> response = new HashMap<>();
            response.put("success", false);
            response.put("message", "Ошибка: " + e.getMessage());
            return ResponseEntity.status(500).body(response);
        }
    }
    
    // Вспомогательные методы для поиска файлов
    private Path findLatestUploadedFile() {
        try {
            return Files.list(uploadsDir)
                    .filter(Files::isRegularFile)
                    .filter(path -> path.toString().endsWith(".csv"))
                    .max((p1, p2) -> {
                        try {
                            return Files.getLastModifiedTime(p1).compareTo(Files.getLastModifiedTime(p2));
                        } catch (IOException e) {
                            return 0;
                        }
                    })
                    .orElse(null);
        } catch (IOException e) {
            return null;
        }
    }
    
    private Path findLatestResultsFile() {
        try {
            return Files.list(Paths.get("outputs"))
                    .filter(Files::isRegularFile)
                    .filter(path -> path.toString().endsWith(".csv"))
                    .filter(path -> path.getFileName().toString().startsWith("routes_"))
                    .max((p1, p2) -> {
                        try {
                            return Files.getLastModifiedTime(p1).compareTo(Files.getLastModifiedTime(p2));
                        } catch (IOException e) {
                            return 0;
                        }
                    })
                    .orElse(null);
        } catch (IOException e) {
            return null;
        }
    }
    
    private Path findLatestMetricsFile(String prefix) {
        try {
            return Files.list(Paths.get("outputs"))
                    .filter(Files::isRegularFile)
                    .filter(path -> path.toString().endsWith(".csv"))
                    .filter(path -> path.getFileName().toString().startsWith(prefix))
                    .max((p1, p2) -> {
                        try {
                            return Files.getLastModifiedTime(p1).compareTo(Files.getLastModifiedTime(p2));
                        } catch (IOException e) {
                            return 0;
                        }
                    })
                    .orElse(null);
        } catch (IOException e) {
            return null;
        }
    }
    
    private Map<String, Object> parseMetricsFile(Path metricsFile, String prefix) {
        Map<String, Object> metrics = new HashMap<>();
        try (BufferedReader br = Files.newBufferedReader(metricsFile)) {
            br.readLine(); // Пропускаем заголовок
            int recordCount = 0;
            while (br.readLine() != null) {
                recordCount++;
            }
            metrics.put(prefix + "_records", recordCount);
        } catch (IOException e) {
            metrics.put(prefix + "_records", 0);
        }
        return metrics;
    }
    
    private int countGraphs() {
        try {
            Path resultsFile = findLatestResultsFile();
            if (resultsFile == null) return 0;
            
            Set<Integer> graphs = new HashSet<>();
            try (BufferedReader br = Files.newBufferedReader(resultsFile)) {
                br.readLine(); // Пропускаем заголовок
                String line;
                while ((line = br.readLine()) != null) {
                    String[] parts = line.split(",");
                    if (parts.length >= 1) {
                        try {
                            int csvGraphId = Integer.parseInt(parts[0].trim());
                            // Конвертируем 1-based ID из CSV в 0-based
                            int frontendGraphId = csvGraphId - 1;
                            graphs.add(frontendGraphId);
                        } catch (NumberFormatException e) {
                            // Пропускаем некорректные строки
                        }
                    }
                }
            }
            return graphs.size();
        } catch (IOException e) {
            return 0;
        }
    }
    
    private int countDrivers() {
        try {
            Path resultsFile = findLatestResultsFile();
            if (resultsFile == null) return 0;
            
            int driverCount = 0;
            try (BufferedReader br = Files.newBufferedReader(resultsFile)) {
                br.readLine(); // Пропускаем заголовок
                while (br.readLine() != null) {
                    driverCount++;
                }
            }
            return driverCount;
        } catch (IOException e) {
            return 0;
        }
    }
    
    private String readTotalCostFromFile(Path costFile) {
        try (BufferedReader br = Files.newBufferedReader(costFile)) {
            String line;
            String lastLine = "";
            while ((line = br.readLine()) != null) {
                lastLine = line;
            }
            // Предполагаем, что последняя строка содержит общую стоимость
            return lastLine.isEmpty() ? "0" : lastLine;
        } catch (IOException e) {
            return "0";
        }
    }
    
    private Path findLatestJsonFile() {
        try {
            return Files.list(Paths.get("outputs"))
                    .filter(Files::isRegularFile)
                    .filter(path -> path.toString().endsWith(".json"))
                    .max((p1, p2) -> {
                        try {
                            return Files.getLastModifiedTime(p1).compareTo(Files.getLastModifiedTime(p2));
                        } catch (IOException e) {
                            return 0;
                        }
                    })
                    .orElse(null);
        } catch (IOException e) {
            return null;
        }
    }
    
    private boolean runQSchemeScripts(String graphId) {
        try {
            // Запускаем pre_schema.py
            ProcessBuilder preSchemaPb = new ProcessBuilder(
                    "python3", "python/QSheme/pre_schema.py",
                    "--data", "python/QSheme/data.csv",
                    "--max-cluster-size", "300",
                    "--out-prefix", "python/QSheme/graph_"
            );
            preSchemaPb.redirectErrorStream(true);
            Process preSchemaProcess = preSchemaPb.start();
            
            // Читаем вывод pre_schema.py
            try (BufferedReader br = new BufferedReader(new InputStreamReader(preSchemaProcess.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null) {
                    System.out.println("[QSCHEME-PRE] " + line);
                }
            }
            
            int preSchemaExit = preSchemaProcess.waitFor();
            System.out.println("pre_schema.py completed with exit code: " + preSchemaExit);
            if (preSchemaExit != 0) {
                System.err.println("pre_schema.py failed with exit code: " + preSchemaExit);
                return false;
            }
            
            // Запускаем block_coordinate_solver.py
            ProcessBuilder solverPb = new ProcessBuilder(
                    "python3", "python/QSheme/block_coordinate_solver.py",
                    "--graphs-root", "python/QSheme",
                    "--fragment-size", "25",
                    "--overlap", "2",
                    "--p", "1",
                    "--max-iter", "1",
                    "--max-qubits-simulate", "25"
            );
            solverPb.redirectErrorStream(true);
            Process solverProcess = solverPb.start();
            
            // Читаем вывод block_coordinate_solver.py
            try (BufferedReader br = new BufferedReader(new InputStreamReader(solverProcess.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null) {
                    System.out.println("[QSCHEME-SOLVER] " + line);
                }
            }
            
            int solverExit = solverProcess.waitFor();
            System.out.println("block_coordinate_solver.py completed with exit code: " + solverExit);
            if (solverExit != 0) {
                System.err.println("block_coordinate_solver.py failed with exit code: " + solverExit);
                return false;
            }
            
            return true;
        } catch (Exception e) {
            System.err.println("Error running QScheme scripts: " + e.getMessage());
            return false;
        }
    }
    
    private Path findQSchemeJsonFile(String graphId) {
        try {
            // Ищем JSON файлы в папке python/QSheme и всех подпапках
            return Files.walk(Paths.get("python/QSheme"))
                    .filter(Files::isRegularFile)
                    .filter(path -> path.toString().endsWith(".json"))
                    // Если указан graphId, предпочтем файлы внутри папки этого графа
                    .sorted((p1, p2) -> {
                        boolean p1Match = p1.toString().contains("graph_" + graphId + "/");
                        boolean p2Match = p2.toString().contains("graph_" + graphId + "/");
                        if (p1Match && !p2Match) return -1;
                        if (!p1Match && p2Match) return 1;
                        try {
                            return Files.getLastModifiedTime(p2).compareTo(Files.getLastModifiedTime(p1));
                        } catch (IOException e) {
                            return 0;
                        }
                    })
                    .findFirst().orElse(null);
        } catch (IOException e) {
            System.err.println("Error searching for QScheme JSON files: " + e.getMessage());
            return null;
        }
    }

    // Разрешает директорию графа с учетом возможного сдвига индексов (0/1-based)
    private Path resolveQShemeGraphDir(String graphId) {
        try {
            int id = Integer.parseInt(graphId);
            List<Path> candidates = new ArrayList<>();
            candidates.add(Paths.get("python/QSheme/graph_" + id));
            candidates.add(Paths.get("python/QSheme/graph_" + (id + 1)));
            if (id > 0) candidates.add(Paths.get("python/QSheme/graph_" + (id - 1)));

            // Сначала выбираем те, где есть qasm_circuits
            for (Path p : candidates) {
                if (Files.exists(p.resolve("qasm_circuits"))) return p;
            }
            // Затем любые существующие
            for (Path p : candidates) {
                if (Files.exists(p)) return p;
            }
        } catch (NumberFormatException ignored) {}
        return Paths.get("python/QSheme/graph_" + graphId);
    }

    // Конвертация выбранного QASM файла в JSON
    private Path convertSelectedQasmFileToJson(String graphId, String qasmFileName) {
        try {
            // Используем одинаковую нумерацию: граф на сайте = граф в контейнере
            int containerGraphId = Integer.parseInt(graphId);
            Path baseDir = Paths.get("python/QSheme/qasm_circuits/graph_" + containerGraphId);
            
            System.out.println("Looking for QASM file: " + qasmFileName + " in " + baseDir.toAbsolutePath());

            // Ищем конкретный файл по имени
            Path qasmFile = Files.walk(baseDir)
                    .filter(Files::isRegularFile)
                    .filter(p -> p.getFileName().toString().equals(qasmFileName))
                    .findFirst()
                    .orElse(null);

            if (qasmFile == null) {
                System.out.println("QASM file not found: " + qasmFileName + " in " + baseDir.toAbsolutePath());
                return null;
            }

            Files.createDirectories(Paths.get("outputs"));
            String jsonFileName = qasmFileName.replace(".qasm", ".json");
            Path jsonOut = Paths.get("outputs").resolve(jsonFileName);

            System.out.println("Converting QASM to JSON: " + qasmFile.toAbsolutePath() + " -> " + jsonOut.toAbsolutePath());

            ProcessBuilder pb = new ProcessBuilder(
                    "python3",
                    "python/converter.py",
                    qasmFile.toAbsolutePath().toString(),
                    jsonOut.toAbsolutePath().toString(),
                    "--launch", "1024"
            );
            pb.redirectErrorStream(true);
            Process proc = pb.start();

            StringBuilder out = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(proc.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null) {
                    out.append(line).append('\n');
                }
            }
            int exit = proc.waitFor();
            System.out.println("converter.py exited with code: " + exit);
            if (exit != 0) {
                System.out.println("converter.py output:\n" + out);
                return null;
            }
            
            if (Files.exists(jsonOut)) {
                System.out.println("JSON file created successfully: " + jsonOut.toAbsolutePath());
                return jsonOut;
            } else {
                System.out.println("JSON file was not created");
                return null;
            }
        } catch (Exception e) {
            System.out.println("Error converting QASM to JSON: " + e.getMessage());
            return null;
        }
    }

    // Возвращает доступные QASM файлы для выбранного графа
    @GetMapping("/api/graph-qasm-files")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> getGraphQasmFiles(@RequestParam("graphId") String graphId) {
        Map<String, Object> res = new HashMap<>();
        try {
            // Используем одинаковую нумерацию: граф на сайте = граф в контейнере
            int containerGraphId = Integer.parseInt(graphId);
            Path baseDir = Paths.get("python/QSheme/qasm_circuits/graph_" + containerGraphId);
            
            System.out.println("=== QASM Files Debug ===");
            System.out.println("Requested graphId: " + graphId);
            System.out.println("Container graphId: " + containerGraphId);
            System.out.println("Looking for QASM files in: " + baseDir.toAbsolutePath());
            System.out.println("Directory exists: " + Files.exists(baseDir));
            
            // Проверяем родительскую папку
            Path parentDir = Paths.get("python/QSheme/qasm_circuits");
            System.out.println("Parent directory exists: " + Files.exists(parentDir));
            if (Files.exists(parentDir)) {
                try {
                    System.out.println("Parent directory contents:");
                    Files.list(parentDir).forEach(p -> System.out.println("  " + p.getFileName()));
                } catch (IOException e) {
                    System.out.println("Error listing parent directory: " + e.getMessage());
                }
            }
            
            // Также проверим альтернативные пути
            Path altParentDir = Paths.get("qasm_circuits");
            System.out.println("Alternative parent directory exists: " + Files.exists(altParentDir));
            if (Files.exists(altParentDir)) {
                try {
                    System.out.println("Alternative parent directory contents:");
                    Files.list(altParentDir).forEach(p -> System.out.println("  " + p.getFileName()));
                } catch (IOException e) {
                    System.out.println("Error listing alternative parent directory: " + e.getMessage());
                }
            }
            
            List<Map<String, String>> qasmFiles = new ArrayList<>();
            if (Files.exists(baseDir)) {
                try {
                    Files.walk(baseDir)
                            .filter(Files::isRegularFile)
                            .filter(p -> p.toString().endsWith(".qasm"))
                            .sorted((p1, p2) -> p1.getFileName().toString().compareTo(p2.getFileName().toString()))
                            .forEach(p -> {
                                Map<String, String> fileInfo = new HashMap<>();
                                fileInfo.put("filename", p.getFileName().toString());
                                fileInfo.put("path", p.toString());
                                qasmFiles.add(fileInfo);
                                System.out.println("Found QASM file: " + p.getFileName().toString());
                            });
                } catch (IOException e) {
                    System.out.println("Error walking directory: " + e.getMessage());
                }
            } else {
                System.out.println("QASM directory not found: " + baseDir.toAbsolutePath());
                
                // Попробуем найти в альтернативном расположении
                Path altBaseDir = Paths.get("qasm_circuits/graph_" + containerGraphId);
                System.out.println("Trying alternative path: " + altBaseDir.toAbsolutePath());
                if (Files.exists(altBaseDir)) {
                    try {
                        Files.walk(altBaseDir)
                                .filter(Files::isRegularFile)
                                .filter(p -> p.toString().endsWith(".qasm"))
                                .sorted((p1, p2) -> p1.getFileName().toString().compareTo(p2.getFileName().toString()))
                                .forEach(p -> {
                                    Map<String, String> fileInfo = new HashMap<>();
                                    fileInfo.put("filename", p.getFileName().toString());
                                    fileInfo.put("path", p.toString());
                                    qasmFiles.add(fileInfo);
                                    System.out.println("Found QASM file in alternative location: " + p.getFileName().toString());
                                });
                    } catch (IOException e) {
                        System.out.println("Error walking alternative directory: " + e.getMessage());
                    }
                } else {
                    System.out.println("Alternative QASM directory also not found: " + altBaseDir.toAbsolutePath());
                }
            }
            
            System.out.println("Total QASM files found: " + qasmFiles.size());
            System.out.println("=== End Debug ===");
            
            res.put("success", true);
            res.put("graphId", graphId);
            res.put("qasmFiles", qasmFiles);
            return ResponseEntity.ok(res);
        } catch (NumberFormatException e) {
            res.put("success", false);
            res.put("message", "Invalid graph ID format");
            return ResponseEntity.badRequest().body(res);
        } catch (Exception e) {
            res.put("success", false);
            res.put("message", e.getMessage());
            return ResponseEntity.status(500).body(res);
        }
    }
    
    // Конвертация NPY файлов в CSV
    private String convertNpyToCsv(Path npyFile1, Path npyFile2) {
        try {
            System.out.println("Converting NPY files to CSV...");
            System.out.println("NPY file 1: " + npyFile1.toAbsolutePath());
            System.out.println("NPY file 2: " + npyFile2.toAbsolutePath());
            
            // Запускаем Python скрипт для конвертации
            ProcessBuilder converterPb = new ProcessBuilder(
                "python3",
                "python/convert.py",
                npyFile1.toAbsolutePath().toString(),
                npyFile2.toAbsolutePath().toString(),
                uploadsDir.resolve("converted_data.csv").toAbsolutePath().toString()
            );
            
            converterPb.redirectErrorStream(true);
            Process converter = converterPb.start();
            
            // Читаем вывод скрипта
            StringBuilder output = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(converter.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null) {
                    output.append(line).append("\n");
                    System.out.println("CONVERTER: " + line);
                }
            }
            
            int exitCode = converter.waitFor();
            
            if (exitCode == 0) {
                System.out.println("NPY to CSV conversion successful");
                return "converted_data.csv";
            } else {
                System.out.println("NPY to CSV conversion failed with exit code: " + exitCode);
                System.out.println("Output: " + output.toString());
                return null;
            }
            
        } catch (Exception e) {
            System.out.println("Error converting NPY to CSV: " + e.getMessage());
            e.printStackTrace();
            return null;
        }
    }
    
    // Расчет общего времени выполнения
    private long calculateTotalProcessingTime() {
        try {
            Path metricsFile = findLatestMetricsFile("metrics_quantum2.csv");
            if (metricsFile == null) {
                return 0;
            }
            
            long totalTime = 0;
            try (BufferedReader br = Files.newBufferedReader(metricsFile)) {
                br.readLine(); // Пропускаем заголовок
                String line;
                while ((line = br.readLine()) != null) {
                    String[] parts = line.split(",");
                    if (parts.length >= 3) {
                        try {
                            totalTime += Long.parseLong(parts[2].trim());
                        } catch (NumberFormatException e) {
                            // Пропускаем некорректные строки
                        }
                    }
                }
            }
            return totalTime;
        } catch (IOException e) {
            return 0;
        }
    }
    
    // Расчет квантовой эффективности
    private int calculateQuantumEfficiency() {
        try {
            Path metricsFile1 = findLatestMetricsFile("metrics_quantum.csv");
            Path metricsFile2 = findLatestMetricsFile("metrics_quantum2.csv");
            
            if (metricsFile1 == null || metricsFile2 == null) {
                return 0;
            }
            
            long time1 = calculateTotalTimeFromFile(metricsFile1);
            long time2 = calculateTotalTimeFromFile(metricsFile2);
            
            if (time1 == 0) {
                return 100; // Если нет данных для сравнения, считаем эффективность 100%
            }
            
            // Эффективность = (время1 - время2) / время1 * 100
            double efficiency = ((double)(time1 - time2) / time1) * 100;
            return Math.max(0, (int)Math.round(efficiency));
        } catch (Exception e) {
            return 0;
        }
    }
    
    // Вспомогательный метод для расчета времени из файла метрик
    private long calculateTotalTimeFromFile(Path metricsFile) {
        try {
            long totalTime = 0;
            try (BufferedReader br = Files.newBufferedReader(metricsFile)) {
                br.readLine(); // Пропускаем заголовок
                String line;
                while ((line = br.readLine()) != null) {
                    String[] parts = line.split(",");
                    if (parts.length >= 3) {
                        try {
                            totalTime += Long.parseLong(parts[2].trim());
                        } catch (NumberFormatException e) {
                            // Пропускаем некорректные строки
                        }
                    }
                }
            }
            return totalTime;
        } catch (IOException e) {
            return 0;
        }
    }
    
    // Запуск декомпозированного квантово вдохновлённого алгоритма
    @PostMapping("/api/run-decomposition")
    @ResponseBody
    public ResponseEntity<Map<String, Object>> runDecompositionAlgorithm() {
        Map<String, Object> response = new HashMap<>();
        
        try {
            System.out.println("Starting decomposition algorithm...");
            
            // Запускаем скрипт pre_processing.py
            ProcessBuilder pb = new ProcessBuilder(
                "python3",
                "python/QSheme/pre_processing.py",
                "new_data_test.csv"
            );
            
            pb.redirectErrorStream(true);
            Process process = pb.start();
            
            // Читаем вывод скрипта
            StringBuilder output = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(process.getInputStream()))) {
                String line;
                while ((line = br.readLine()) != null) {
                    output.append(line).append("\n");
                    System.out.println("DECOMPOSITION: " + line);
                }
            }
            
            int exitCode = process.waitFor();
            
            if (exitCode == 0) {
                response.put("success", true);
                response.put("message", "Декомпозированный алгоритм выполнен успешно");
                response.put("executionTime", "Выполнено");
                System.out.println("Decomposition algorithm completed successfully");
            } else {
                response.put("success", false);
                response.put("message", "Ошибка выполнения декомпозированного алгоритма: " + output.toString());
                System.out.println("Decomposition algorithm failed with exit code: " + exitCode);
            }
            
        } catch (Exception e) {
            response.put("success", false);
            response.put("message", "Ошибка запуска декомпозированного алгоритма: " + e.getMessage());
            System.err.println("Error running decomposition algorithm: " + e.getMessage());
            e.printStackTrace();
        }
        
        return ResponseEntity.ok(response);
    }
}

