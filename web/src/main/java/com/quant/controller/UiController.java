package com.quant.controller;

import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

import java.nio.file.*;
import java.util.*;

@Controller
public class UiController {

    private final Path outputsDir = Paths.get("outputs");

    @GetMapping("/metrics")
    public String metrics(Model model) {
        List<String> files = new ArrayList<>();
        if (Files.exists(outputsDir)) {
            try (DirectoryStream<Path> ds = Files.newDirectoryStream(outputsDir)) {
                for (Path p : ds) files.add(p.getFileName().toString());
            } catch (Exception ignored) {}
        }
        model.addAttribute("files", files);
        return "metrics";
    }
}

