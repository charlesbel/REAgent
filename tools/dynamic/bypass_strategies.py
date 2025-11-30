# tools/dynamic/bypass_strategies.py


class FridaScripts:
    """
    Catalogue des scripts Frida injectables.
    Centralise la logique JS pour garder le code Python propre.
    """

    @staticmethod
    def get_antidebug():
        """Script robuste pour bypass IsDebuggerPresent (Kernel32)"""
        # Note: Ce script ne fait qu'un hook. Le LLM doit s'en servir pour diagnostiquer.
        return """
        try {
            send({type: "INFO", msg: "Initiation du bypass Anti-Debug..."});
            var kernel32 = Process.getModuleByName("kernel32.dll");
            var pIsDebug = kernel32.getExportByName("IsDebuggerPresent");

            if (pIsDebug) {
                send({type: "SUCCESS", msg: "Fonction trouvée à: " + pIsDebug});
                Interceptor.attach(pIsDebug, {
                    onLeave: function (retval) {
                        send({type: "WARN", msg: "DETECTION: IsDebuggerPresent appelé ! Retour original: " + retval});
                        retval.replace(ptr(0));
                        send({type: "SUCCESS", msg: "PATCH APPLIQUÉ (Return 0)"});
                    }
                });
                send({type: "INFO", msg: "Hook actif. En attente d'appels..."});
            } else {
                send({type: "ERROR", msg: "Export IsDebuggerPresent introuvable dans kernel32"});
            }
        } catch (e) {
            send({type: "CRITICAL", msg: "Erreur JS: " + e.message});
        }
        """

    @staticmethod
    def get_api_tracer(target_func):
        """Script générique pour tracer n'importe quelle API"""
        # Utilise f-string pour injecter le nom de la fonction
        return f"""
        try {{
            var targetName = "{target_func}";
            send({{type: "INFO", msg: "Recherche de " + targetName + "..."}});
            
            var target = null;
            // Stratégie 1 : Chercher explicitement dans Kernel32
            try {{
                var k32 = Process.getModuleByName("kernel32.dll");
                target = k32.getExportByName(targetName);
            }} catch(e) {{}}

            // Stratégie 2 : Chercher dans User32
            if (!target) {{
                try {{
                    var u32 = Process.getModuleByName("user32.dll");
                    target = u32.getExportByName(targetName);
                }} catch(e) {{}}
            }}

            // Stratégie 3 : Fallback global
            if (!target) {{
                target = Module.findExportByName(null, targetName);
            }}

            if (target) {{
                send({{type: "SUCCESS", msg: "Fonction trouvée à " + target}});
                Interceptor.attach(target, {{
                    onEnter: function(args) {{
                        send({{type: "LOG", msg: "APPEL DÉTECTÉ: " + targetName}});
                    }}
                }});
            }} else {{
                send({{type: "ERROR", msg: "Fonction introuvable: " + targetName}});
            }}
        }} catch (e) {{
            send({{type: "CRITICAL", msg: "Erreur JS: " + e.message}});
        }}
        """
