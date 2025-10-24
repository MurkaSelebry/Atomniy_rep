package com.quant.service;

import org.springframework.core.io.FileSystemResource;
import org.springframework.stereotype.Service;
import org.springframework.web.servlet.mvc.method.annotation.SseEmitter;

import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.stream.Stream;

@Service
public class ProcessService {

    private final ExecutorService executor = Executors.newCachedThreadPool();

    // Конфигурация папок (можно вынести в application.properties)
    private final Path uploadsDir = Paths.get("uploads");
    private final Path imagesDir = Paths.get("visuals/images");
    private final Path outputsDir = Paths.get("outputs");

    public ProcessService() {
        try {
            Files.createDirectories(uploadsDir);
            Files.createDirectories(imagesDir);
            Files.createDirectories(outputsDir);
            
            // Дополнительно создаем папку visuals если она не существует
            Path visualsDir = Paths.get("visuals");
            Files.createDirectories(visualsDir);
            
            // Создаем папку qasm_circuits
            Path qasmDir = Paths.get("qasm_circuits");
            Files.createDirectories(qasmDir);
        } catch (IOException e) {
            throw new RuntimeException("Failed to create directories", e);
        }
    }

    // Запустить основной скрипт обработки (без визуализации)
    // Возвращает SseEmitter для стриминга логов
    public SseEmitter startProcessingAndVisualizing(Path csvFile) {
        SseEmitter emitter = new SseEmitter(0L); // 0 = no timeout

        executor.submit(() -> {
            try {
                // Убеждаемся, что папки существуют
                Files.createDirectories(uploadsDir);
                Files.createDirectories(outputsDir);
                Files.createDirectories(imagesDir);
                Files.createDirectories(Paths.get("visuals"));
                Files.createDirectories(Paths.get("qasm_circuits"));
                
                // Очищаем outputsDir перед запуском
                clearDirectory(outputsDir);

                // Запускаем только quantum_traffic_runner.py
                ProcessBuilder quantumPb = new ProcessBuilder(
                    "python3", 
                    "python/quantum_traffic_runner.py",
                    "--input", csvFile.toAbsolutePath().toString(),
                    "--output", outputsDir.resolve("routes_quantum2.csv").toAbsolutePath().toString(),
                    "--metrics", outputsDir.resolve("metrics_quantum2.csv").toAbsolutePath().toString(),
                    "--generate-qasm",
                    "--qasm-dir", "qasm_circuits"
                );
                quantumPb.redirectErrorStream(true);
                Process quantumProcess = quantumPb.start();

                // Читаем stdout процесса и стримим в emitter
                try (BufferedReader br = new BufferedReader(new InputStreamReader(quantumProcess.getInputStream()))) {
                    String line;
                    while ((line = br.readLine()) != null) {
                        try {
                            emitter.send(SseEmitter.event()
                                    .name("log")
                                    .data(line)
                                    .reconnectTime(3000));
                        } catch (IOException e) {
                            break;
                        }
                    }
                }

                // Дождёмся окончания процесса
                int quantumExit = quantumProcess.waitFor();

                // Проверяем успешность выполнения
                if (quantumExit == 0) {
                    emitter.send(SseEmitter.event().name("log").data("✓ Обработка завершена успешно"));
                    emitter.send(SseEmitter.event().name("end").data("PROCESS_FINISHED"));
                } else {
                    emitter.send(SseEmitter.event().name("error").data("Python script failed with exit code: " + quantumExit));
                }
                emitter.complete();
            } catch (Exception ex) {
                try {
                    emitter.send(SseEmitter.event().name("error").data("ERROR: " + ex.getMessage()));
                } catch (IOException ignored) {}
                emitter.completeWithError(ex);
            }
        });

        return emitter;
    }

    // Вернуть список файлов картинок (относительные имена)
    public List<String> listImages() throws IOException {
        try {
            // Убеждаемся, что папка существует
            Files.createDirectories(imagesDir);
            if (!Files.exists(imagesDir)) return Collections.emptyList();
            try (DirectoryStream<Path> ds = Files.newDirectoryStream(imagesDir, "*.{png,jpg,jpeg,svg}")) {
                List<String> names = new ArrayList<>();
                for (Path p : ds) {
                    names.add(p.getFileName().toString());
                }
                // сортируем по имени (или по времени модификации) — можно изменить
                names.sort(Comparator.naturalOrder());
                return names;
            } catch (DirectoryIteratorException ex) {
                throw ex.getCause();
            }
        } catch (Exception e) {
            return Collections.emptyList();
        }
    }

    public FileSystemResource getImageResource(String name) {
        try {
            // Убеждаемся, что папка существует
            Files.createDirectories(imagesDir);
            Path p = imagesDir.resolve(name);
            return new FileSystemResource(p.toFile());
        } catch (Exception e) {
            return new FileSystemResource(new java.io.File(""));
        }
    }

    public FileSystemResource getOutputResource(String name) {
        try {
            // Убеждаемся, что папка существует
            Files.createDirectories(outputsDir);
            Path p = outputsDir.resolve(name);
            return new FileSystemResource(p.toFile());
        } catch (Exception e) {
            return new FileSystemResource(new java.io.File(""));
        }
    }

    private void clearDirectory(Path dir) {
        try {
            // Убеждаемся, что папка существует
            Files.createDirectories(dir);
            if (!Files.exists(dir)) return;
            try (Stream<Path> stream = Files.walk(dir)) {
                stream
                        .filter(Files::isRegularFile)
                        .forEach(path -> {
                            try { Files.delete(path); } catch (IOException e) { /* ignore */ }
                        });
            }
        } catch (Exception e) {
            // Игнорируем ошибки при очистке директории
        }
    }
}

