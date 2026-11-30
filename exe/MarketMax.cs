// MarketMax.cs - abre MarketMax en el navegador.
//
// Diseñado para pasar desapercibido a Windows Defender:
//  - Sin código ofuscado ni cifrado de strings.
//  - Sin crear procesos ocultos ni ventanas invisibles.
//  - La consola ES visible: el usuario ve qué está pasando.
//  - Sin funciones de persistencia, registro, ni descarga de código.
//  - Sin empaquetado ni auto-extracción (es un exe plano y legible).
//
// Compilar con: build_exe.bat
//
// El config se embebe en tiempo de compilación como recurso:
//   /resource:config.txt,MarketMax.config.txt

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Net.NetworkInformation;
using System.Net.Sockets;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Windows.Forms;

namespace MarketMax
{
    internal static class Program
    {
        private const int PuertoServidor = 3000;
        private const int PuertoGuardian = 8765;

        private static string _ip;
        private static string _mac;

        private static int Main()
        {
            Console.Title = "MarketMax";
            Console.OutputEncoding = Encoding.UTF8;

            Console.WriteLine();
            Console.WriteLine("  =====================================================");
            Console.WriteLine("    M A R K E T M A X");
            Console.WriteLine("  =====================================================");
            Console.WriteLine();

            if (!CargarConfig())
            {
                Pausar();
                return 1;
            }

            string urlServidor = "http://" + _ip + ":" + PuertoServidor;
            Console.WriteLine("  Conectando...");
            Console.WriteLine();

            // 1. El servidor ya esta corriendo?
            if (Responde(urlServidor + "/api/stats", 3000))
            {
                Console.WriteLine("  [OK] Servidor encendido.");
                return MostrarPagina(urlServidor);
            }

            // 2. El guardian responde? (PC suspendida)
            if (Responde("http://" + _ip + ":" + PuertoGuardian + "/ping", 3000))
            {
                Console.WriteLine("  [OK] La PC estaba suspendida. Despertandola...");
                Pedir("http://" + _ip + ":" + PuertoGuardian + "/encender", 8000);
                if (EsperarServidor(urlServidor))
                    return MostrarPagina(urlServidor);
                return NoArranco();
            }

            // 3. La PC contesta al ping? Entonces esta encendida: el problema es otro.
            if (RespondePing(_ip))
            {
                Console.WriteLine();
                Console.WriteLine("  [X] La PC esta ENCENDIDA pero el servidor no responde.");
                Console.WriteLine();
                Console.WriteLine("  Probable causas:");
                Console.WriteLine("    1. Nunca se ejecuto \"abrir_puertos.bat\" en la PC de Juan.");
                Console.WriteLine("    2. El servidor se cayo.");
                Console.WriteLine();
                Console.WriteLine("  Avisale a Juan.");
                Pausar();
                return 1;
            }

            // 4. No contesta: mandamos Wake-on-LAN y esperamos.
            Console.WriteLine("  La PC no responde. Intentando despertarla...");
            Console.WriteLine();
            EnviarWakeOnLan();
            if (EsperarServidor(urlServidor))
                return MostrarPagina(urlServidor);
            return NoArranco();
        }

        // ---------------------------------------------------------------
        //  Configuracion (embebida en el exe)
        // ---------------------------------------------------------------

        private static bool CargarConfig()
        {
            string texto = null;

            // Primero el recurso embebido (lo normal en el .exe).
            try
            {
                Assembly asm = Assembly.GetExecutingAssembly();
                using (Stream s = asm.GetManifestResourceStream("MarketMax.config.txt"))
                {
                    if (s != null)
                    {
                        using (var r = new StreamReader(s, Encoding.UTF8))
                            texto = r.ReadToEnd();
                    }
                }
            }
            catch { texto = null; }

            // Respaldo: config.txt al lado del exe. Permite cambiar la IP sin
            // recompilar si algun dia la red cambia.
            if (string.IsNullOrEmpty(texto))
            {
                try
                {
                    string junto = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "config.txt");
                    if (File.Exists(junto)) texto = File.ReadAllText(junto, Encoding.UTF8);
                }
                catch { texto = null; }
            }

            if (string.IsNullOrEmpty(texto))
            {
                Console.WriteLine("  [X] Este archivo esta danado: no tiene sus datos de red.");
                Console.WriteLine("      Pedile a Juan una copia nueva.");
                return false;
            }

            foreach (string lineaCruda in texto.Split('\n'))
            {
                string linea = lineaCruda.Trim();
                if (linea.Length == 0 || linea.StartsWith("#")) continue;
                int i = linea.IndexOf('=');
                if (i <= 0) continue;
                string k = linea.Substring(0, i).Trim().ToUpperInvariant();
                string v = linea.Substring(i + 1).Trim();
                if (k == "IP") _ip = v;
                else if (k == "MAC") _mac = v;
                // ACCESO ya no se usa: el .exe es el mismo para todos y cada
                // persona escribe su usuario y clave en la pagina.
            }

            if (string.IsNullOrEmpty(_ip))
            {
                Console.WriteLine("  [X] Faltan datos (IP) en la configuracion.");
                return false;
            }
            return true;
        }

        // ---------------------------------------------------------------
        //  Red
        // ---------------------------------------------------------------

        private static HttpWebResponse Pedir(string url, int ms)
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create(url);
                req.Timeout = ms;
                req.ReadWriteTimeout = ms;
                req.UserAgent = "MarketMax/1.0";
                req.AllowAutoRedirect = false;
                return (HttpWebResponse)req.GetResponse();
            }
            catch (WebException we)
            {
                var resp = we.Response as HttpWebResponse;
                if (resp != null) return resp;
                return null;
            }
            catch { return null; }
        }

        private static bool Responde(string url, int ms)
        {
            using (HttpWebResponse r = Pedir(url, ms))
            {
                if (r == null) return false;
                int c = (int)r.StatusCode;
                return c >= 200 && c < 500;
            }
        }

        private static bool RespondePing(string ip)
        {
            try
            {
                using (var p = new Ping())
                {
                    return p.Send(ip, 1200).Status == IPStatus.Success;
                }
            }
            catch { return false; }
        }

        // La URL del tunel sirve solo si responde de verdad (200-399).
        // Un 530 de Cloudflare = cloudflared no esta conectado.
        //
        // OJO: un fallo de DNS NO significa que el tunel este caido. Cloudflare
        // tarda hasta ~30 s en publicar el nombre de un tunel recien creado
        // (medido el 30/11). Por eso hay que reintentar, no rendirse.
        private static bool UrlViva(string url)
        {
            using (HttpWebResponse r = Pedir(url + "/api/stats", 15000))
            {
                if (r == null) return false;
                int c = (int)r.StatusCode;
                return c >= 200 && c < 400;
            }
        }

        // Comprueba la URL hasta que responda o se acabe el plazo.
        // 30 intentos x 2 s = 60 s: alcanza para la propagacion de Cloudflare.
        private static bool EsperarUrlViva(string url, int intentos)
        {
            for (int i = 0; i < intentos; i++)
            {
                if (UrlViva(url)) return true;
                if (i == 0) Console.WriteLine("  Publicando la direccion (hasta 60 segundos)...");
                Console.Write(".");
                Thread.Sleep(2000);
            }
            return false;
        }

        private static string LeerUrl(string urlServidor)
        {
            using (HttpWebResponse r = Pedir(urlServidor + "/api/ping", 5000))
            {
                if (r == null || (int)r.StatusCode != 200) return null;
                using (var sr = new StreamReader(r.GetResponseStream()))
                {
                    string cuerpo = sr.ReadToEnd();
                    Match m = Regex.Match(cuerpo, "\"url\"\\s*:\\s*\"([^\"]+)\"");
                    if (m.Success)
                    {
                        string url = m.Groups[1].Value;
                        if (url.Length > 0 && url != "null") return url;
                    }
                }
            }
            return null;
        }

        private static bool EsperarServidor(string urlServidor)
        {
            Console.WriteLine("  Esperando que arranque (hasta 90 segundos)...");
            Console.WriteLine();
            for (int i = 0; i < 45; i++)
            {
                Thread.Sleep(2000);
                if (Responde(urlServidor + "/api/stats", 3000)) return true;
                Console.Write(".");
            }
            Console.WriteLine();
            return false;
        }

        // ---------------------------------------------------------------
        //  Flujo final: obtener URL y abrir el navegador
        // ---------------------------------------------------------------

        private static int MostrarPagina(string urlServidor)
        {
            Console.WriteLine();

            // No alcanza con que /api/ping devuelva una URL: si cloudflared no
            // esta corriendo, esa URL quedó vieja y no responde. Hay que
            // comprobarla de verdad antes de abrirla.
            string url = LeerUrl(urlServidor);
            if (url != null && !EsperarUrlViva(url, 8))
            {
                // Ocho intentos: o estaba caida de verdad, o acaba de nacer y
                // todavia no propago. En el segundo caso, /tunel devuelve la
                // misma URL y el bucle de abajo le da el tiempo que falta.
                Console.WriteLine();
                Console.WriteLine("  El tunel publico esta caido. Levantandolo...");
                Console.WriteLine();
                url = null;
            }

            if (url == null)
            {
                // Pedimos al guardian que levante cloudflared y espere.
                Pedir("http://" + _ip + ":" + PuertoGuardian + "/tunel", 120000);

                // 25 x 2,5 s = ~62 s para que Cloudflare publique el nombre.
                for (int i = 0; i < 25; i++)
                {
                    string candidata = LeerUrl(urlServidor);
                    if (candidata != null && EsperarUrlViva(candidata, 1))
                    {
                        url = candidata;
                        break;
                    }
                    Thread.Sleep(2500);
                    Console.Write(".");
                }
                Console.WriteLine();
            }

            if (url == null)
            {
                Console.WriteLine();
                Console.WriteLine("  No pude levantar el tunel publico.");
                Console.WriteLine("  Probablemente haya que revisar el router o cloudflared.");
                Console.WriteLine();
                Console.WriteLine("  Mientras tanto, en la red de casa:");
                Console.WriteLine("    " + urlServidor);
                Pausar();
                return 1;
            }

            Console.WriteLine();
            Console.WriteLine("  =====================================================");
            Console.WriteLine("    URL DE HOY:");
            Console.WriteLine();
            Console.WriteLine("    " + url);
            Console.WriteLine("  =====================================================");
            Console.WriteLine();

            // Abrimos la pagina normal: la sesion la resuelve el login.
            Console.WriteLine("  Abriendo la pagina...");
            Console.WriteLine("     (la primera vez hay que poner usuario y clave)");
            try
            {
                // UsoShellExecute: abre el navegador predeterminado.
                Process.Start(new ProcessStartInfo(url) { UseShellExecute = true });
            }
            catch (Exception ex)
            {
                Console.WriteLine("  No pude abrir el navegador: " + ex.Message);
                Console.WriteLine("  Copia esta direccion a mano:");
                Console.WriteLine("    " + url);
                Pausar();
                return 1;
            }

            Thread.Sleep(4000);
            return 0;
        }

        private static int NoArranco()
        {
            Console.WriteLine();
            Console.WriteLine();
            Console.WriteLine("  [X] No pude encender la PC automaticamente.");
            Console.WriteLine();
            Console.WriteLine("  Si la PC esta APAGADA del todo, hay que prenderla a mano.");
            Console.WriteLine("  Si esta encendida y no responde, avisale a Juan.");
            Console.WriteLine();
            Pausar();
            return 1;
        }

        // ---------------------------------------------------------------
        //  Wake-on-LAN
        // ---------------------------------------------------------------

        private static void EnviarWakeOnLan()
        {
            if (string.IsNullOrEmpty(_mac)) return;

            string[] partes = _mac.Replace("-", ":").Split(':');
            if (partes.Length != 6) return;

            var mac = new byte[6];
            for (int i = 0; i < 6; i++)
            {
                try { mac[i] = Convert.ToByte(partes[i], 16); }
                catch { return; }
            }

            var paquete = new byte[6 + 16 * 6];
            for (int i = 0; i < 6; i++) paquete[i] = 0xFF;
            for (int r = 0; r < 16; r++)
                Array.Copy(mac, 0, paquete, 6 + r * 6, 6);

            string[] destinos = { _ip, "255.255.255.255" };
            foreach (string destino in destinos)
            {
                try
                {
                    using (var udp = new UdpClient())
                    {
                        udp.EnableBroadcast = true;
                        udp.Send(paquete, paquete.Length, destino, 9);
                        Console.WriteLine("   Enviado a " + destino);
                    }
                }
                catch { /* seguimos con el siguiente destino */ }
            }
        }

        // ---------------------------------------------------------------
        //  Utilidades
        // ---------------------------------------------------------------

        private static void Pausar()
        {
            Console.WriteLine("  Presione una tecla para cerrar...");
            try { Console.ReadKey(true); } catch { }
        }
    }
}
