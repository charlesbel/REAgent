# tools/dynamic/memory_scanner.py


class MemoryScanner:
    @staticmethod
    def get_scan_script(pattern_string):
        """
        Génère un script Frida pour scanner la mémoire (Heap/Stack).
        pattern_string: La chaîne à chercher (ex: "Hello").
        """
        # Conversion string -> pattern hex pour Frida (ex: "48 65 6c 6c 6f")
        hex_pattern = " ".join("{:02x}".format(ord(c)) for c in pattern_string)

        return f"""
        try {{
            var pattern = "{hex_pattern}";
            var str_target = "{pattern_string}";
            
            send({{type: "INFO", msg: "🚀 Scanning memory for: " + str_target + " [" + pattern + "]"}});
            // On scanne les plages en lecture/écriture (rw-) où les données sont typiquement stockées.
            var ranges = Process.enumerateRanges('rw-');
            var found = false;

            Memory.scan(ranges, pattern, {{
                onMatch: function(address, size) {{
                    found = true;
                    send({{
                        type: "SUCCESS", 
                        msg: "FOUND '" + str_target + "' at " + address,
                        address: address.toString(),
                        details: "Input data located in memory."
                    }});
                    
                    // On s'arrête à la première occurrence pour l'instant
                    return "stop"; 
                }},
                onError: function(reason) {{
                    // Ignorer les erreurs d'accès mémoire (fréquent)
                }},
                onComplete: function() {{
                    if (!found) {{
                        send({{type: "WARN", msg: "Pattern not found in RW- memory."}});
                    }}
                }}
            }});
        }} catch (e) {{
            send({{type: "ERROR", msg: "Scan Script Error: " + e.message}});
        }}
        """
