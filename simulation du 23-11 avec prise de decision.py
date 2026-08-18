import tkinter as tk
from tkinter import ttk, messagebox
import math
import random
import time
import threading
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# ==========================================
# PARAMÈTRES GLOBAUX (Basés sur la Thèse)
# ==========================================
# Chapitre 4 : Paramètres physiques
RAYON_RADIO_DEFAULT = 120  # Portée en pixels (équivalent ~25m)
ENERGIE_MAX = 1000         # Joules (simulés)
CONSO_TX = 10              # Coût transmission
CONSO_RX = 5               # Coût réception
CONSO_IDLE = 0.1           # Coût veille active
CONSO_SLEEP = 0.001        # Coût sommeil profond
CONSO_ROUTING = 2          # Coût maintenance protocole

# Couleurs
COLOR_ALIVE = "#4CAF50" # Vert
COLOR_WEAK = "#FFC107"  # Orange
COLOR_DEAD = "#212121"  # Noir
COLOR_SLEEP = "#E0E0E0" # Gris clair (Dort)

class Statistics:
    """Collecte les données pour les graphiques (Chapitre 5)"""
    def __init__(self):
        self.sent_packets = 0
        self.received_packets = 0
        self.lost_packets = 0
        self.total_energy_consumed = 0
        self.history_energy = []
        self.history_loss = []
        self.time_steps = []

class Node:
    def __init__(self, canvas, node_id, x, y, radio_range):
        self.canvas = canvas
        self.id = node_id
        self.x = x
        self.y = y
        self.radio_range = radio_range
        self.energy = ENERGIE_MAX
        self.is_sleeping = False
        self.voisins = []
        
        # Graphique
        self.body = canvas.create_oval(x-10, y-10, x+10, y+10, fill=COLOR_ALIVE, tags=f"n{id}")
        self.lbl = canvas.create_text(x, y-20, text=f"N{id}", tags=f"n{id}")
        self.range_circle = canvas.create_oval(x-radio_range, y-radio_range, 
                                             x+radio_range, y+radio_range, 
                                             outline="#DDDDDD", state='hidden', tags=f"range{id}")

    def update_color(self):
        if self.energy <= 0:
            self.canvas.itemconfig(self.body, fill=COLOR_DEAD)
        elif self.is_sleeping:
            self.canvas.itemconfig(self.body, fill=COLOR_SLEEP)
        elif self.energy < ENERGIE_MAX * 0.2:
            self.canvas.itemconfig(self.body, fill=COLOR_WEAK)
        else:
            self.canvas.itemconfig(self.body, fill=COLOR_ALIVE)

    def consume(self, amount):
        if self.energy > 0:
            self.energy -= amount
            if self.energy < 0: self.energy = 0
            self.update_color()

    def distance(self, other_node):
        return math.sqrt((self.x - other_node.x)**2 + (self.y - other_node.y)**2)

class SimulatorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulateur RCSF - Avec Module Cognitif (Thèse C. Ramassamy)")
        self.root.geometry("1200x850")  # Un peu plus haut pour les logs
        
        self.nodes = []
        self.stats = Statistics()
        self.running = False
        self.simulation_step = 0
        
        self.setup_ui()
        
    def setup_ui(self):
        # --- PANNEAU DE GAUCHE (Contrôles) ---
        panel = ttk.Frame(self.root, padding=10)
        panel.pack(side=tk.LEFT, fill=tk.Y)
        
        # TITRE
        ttk.Label(panel, text="LABORATOIRE VIRTUEL", font=("Arial", 14, "bold")).pack(pady=10)
        
        # --- BOUTON COGNITIF (NOUVEAU) ---
        cog_frame = ttk.LabelFrame(panel, text="IA & Aide à la décision (Chap 5)", padding=10)
        cog_frame.pack(fill=tk.X, pady=10)
        
        btn_optimize = tk.Button(cog_frame, text="✨ OPTIMISATION AUTOMATIQUE", 
                                 bg="#673AB7", fg="white", font=("Arial", 10, "bold"),
                                 command=self.apply_cognitive_logic)
        btn_optimize.pack(fill=tk.X)
        
        ttk.Label(cog_frame, text="Analyse les contraintes et\nconfigure le réseau idéal.", 
                  font=("Arial", 8, "italic"), foreground="gray").pack(pady=5)

        # 1. Paramètres Topologie (Entrées utilisateur)
        lb_frame = ttk.LabelFrame(panel, text="1. Contraintes (Entrées)")
        lb_frame.pack(fill=tk.X, pady=5)
        
        self.nb_nodes_var = tk.IntVar(value=25)
        ttk.Label(lb_frame, text="Densité (Nb Nœuds):").pack()
        ttk.Scale(lb_frame, from_=5, to=100, variable=self.nb_nodes_var, orient=tk.HORIZONTAL).pack()
        
        # Choix du trafic (L'application)
        ttk.Label(lb_frame, text="Type de Trafic:").pack(pady=(10,0))
        self.traffic_type = tk.StringVar(value="Régulier")
        ttk.Radiobutton(lb_frame, text="Régulier (Monitoring)", variable=self.traffic_type, value="Régulier").pack(anchor=tk.W)
        ttk.Radiobutton(lb_frame, text="Fort Débit (Streaming)", variable=self.traffic_type, value="Fort").pack(anchor=tk.W)
        ttk.Radiobutton(lb_frame, text="Par à-coups (Alarme)", variable=self.traffic_type, value="Burst").pack(anchor=tk.W)

        self.range_var = tk.IntVar(value=100) # Portée invisible mais utilisée

        # Boutons de génération
        frame_gen = ttk.Frame(lb_frame)
        frame_gen.pack(pady=5)
        ttk.Button(frame_gen, text="Topologie Aléatoire", command=self.generate_random).pack(side=tk.LEFT, padx=2)
        ttk.Button(frame_gen, text="Topologie Grille", command=self.generate_grid).pack(side=tk.LEFT, padx=2)

        # 2. Configuration Système (Sorties de l'IA ou Manuelles)
        proto_frame = ttk.LabelFrame(panel, text="2. Configuration Système (Sorties)")
        proto_frame.pack(fill=tk.X, pady=5)
        
        self.protocol_var = tk.StringVar(value="AODV (Réactif)")
        ttk.Label(proto_frame, text="Protocole de Routage:").pack()
        self.combo_proto = ttk.Combobox(proto_frame, textvariable=self.protocol_var, 
                     values=["AODV (Réactif)", "DSDV (Proactif)"])
        self.combo_proto.pack()
        
        self.duty_cycle_var = tk.BooleanVar(value=False)
        self.chk_duty = ttk.Checkbutton(proto_frame, text="Mode Sommeil (Duty Cycle)", variable=self.duty_cycle_var)
        self.chk_duty.pack(pady=5)

        # Contrôles Simulation
        sim_frame = ttk.Frame(panel)
        sim_frame.pack(pady=20)
        self.btn_start = ttk.Button(sim_frame, text="▶ LANCER SIMULATION", command=self.start_simulation)
        self.btn_start.pack()
        ttk.Button(sim_frame, text="■ STOP & RÉSULTATS", command=self.stop_simulation).pack(pady=5)
        
        # Log
        self.log_widget = tk.Text(panel, height=12, width=35, font=("Consolas", 9), bg="#F0F0F0")
        self.log_widget.pack(pady=10, fill=tk.BOTH, expand=True)

        # --- ZONE CENTRALE ---
        self.canvas = tk.Canvas(self.root, bg="white", width=600, height=800)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Binding souris
        self.drag_data = {"item": None, "x": 0, "y": 0}
        self.canvas.bind("<ButtonPress-1>", self.on_drag_start)
        self.canvas.bind("<B1-Motion>", self.on_drag_motion)
        self.canvas.bind("<ButtonRelease-1>", self.on_drag_stop)

    def log(self, msg, color="black"):
        self.log_widget.tag_config(color, foreground=color)
        self.log_widget.insert(tk.END, f"> {msg}\n", color)
        self.log_widget.see(tk.END)

    # ============================================================
    #  LA LOGIQUE COGNITIVE (C'est ici que l'intelligence opère)
    # ============================================================
    def apply_cognitive_logic(self):
        """
        Implémente l'arbre de décision du Chapitre 5 de la thèse.
        Analyse les contraintes et force les meilleurs paramètres.
        """
        # 1. Acquisition des contraintes (Situation)
        n_nodes = self.nb_nodes_var.get()
        traffic = self.traffic_type.get()
        
        self.log(f"--- ANALYSE COGNITIVE ---", "blue")
        self.log(f"Situation : {n_nodes} nœuds, Trafic {traffic}")

        recommendation_proto = ""
        recommendation_sleep = False
        reason = ""

        # 2. Arbre de décision (Logique Thèse)
        
        # CAS A : Trafic Intense (Vidéo/Streaming)
        if traffic == "Fort":
            recommendation_proto = "AODV (Réactif)"
            recommendation_sleep = False # SURTOUT PAS de sommeil, on perdrait trop de paquets
            reason = "Priorité : Fiabilité & Débit.\n-> Sommeil désactivé pour éviter pertes.\n-> AODV choisi pour gérer la congestion."

        # CAS B : Trafic par à-coups (Alarme rare)
        elif traffic == "Burst":
            recommendation_proto = "AODV (Réactif)"
            recommendation_sleep = True # On doit économiser entre deux crises
            reason = "Priorité : Survie (Énergie).\n-> Sommeil activé (longs silences).\n-> AODV réagit mieux au réveil que DSDV."

        # CAS C : Trafic Régulier
        else: # Régulier
            # Sous-cas : Densité du réseau
            if n_nodes < 30:
                recommendation_proto = "DSDV (Proactif)"
                recommendation_sleep = True
                reason = "Réseau petit & stable.\n-> DSDV maintient les routes sans surcoût excessif.\n-> Sommeil modéré possible."
            else:
                recommendation_proto = "AODV (Réactif)"
                recommendation_sleep = True
                reason = "Réseau dense.\n-> DSDV trop coûteux (maintenance tables).\n-> Passage sur AODV."

        # 3. Application des paramètres
        self.protocol_var.set(recommendation_proto)
        self.duty_cycle_var.set(recommendation_sleep)
        
        # Feedback visuel
        messagebox.showinfo("Optimisation Terminée", f"Configuration appliquée :\n\n{reason}")
        self.log(f"APPLICATION : {recommendation_proto} + Sommeil={recommendation_sleep}", "green")

    # --- (Le reste du code est identique : generate, start, run_loop, etc.) ---
    # Copiez ici les méthodes : generate_random, generate_grid, reset_sim, 
    # start_simulation, stop_simulation, run_loop, emit_packet, find_path, 
    # show_results et les fonctions de drag&drop du code précédent.
    
    # Pour que le code soit complet, je remets les méthodes minimales nécessaires 
    # pour que le bouton fonctionne visuellement, mais IL FAUT GARDER LE MOTEUR DU CODE PRECEDENT.
    
    def generate_random(self):
        # Code identique au précédent
        self.reset_sim()
        n = self.nb_nodes_var.get()
        r = self.range_var.get()
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        for i in range(n):
            x, y = random.randint(20, w-20), random.randint(20, h-20)
            self.nodes.append(Node(self.canvas, i, x, y, r))
        self.log(f"Génération: {n} nœuds aléatoires")

    def generate_grid(self):
        # Code identique au précédent
        self.reset_sim()
        n = self.nb_nodes_var.get()
        r = self.range_var.get()
        cols = int(math.sqrt(n))
        gap = r * 0.8 
        for i in range(n):
            x = 50 + (i % cols) * gap
            y = 50 + (i // cols) * gap
            self.nodes.append(Node(self.canvas, i, x, y, r))
        self.log(f"Génération: {n} nœuds en grille")

    def reset_sim(self):
        self.canvas.delete("all")
        self.nodes = []
        self.stats = Statistics()
        self.running = False

    def start_simulation(self):
        if not self.nodes: return
        self.running = True
        self.simulation_step = 0
        self.btn_start.config(state="disabled")
        threading.Thread(target=self.run_loop, daemon=True).start()

    def stop_simulation(self):
        self.running = False
        self.btn_start.config(state="normal")
        self.show_results()
        
    # ... (Insérer ici run_loop, emit_packet, etc. du code précédent) ...
    # Je remets run_loop pour la cohérence des variables traffic et proto
    
    def run_loop(self):
        traffic = self.traffic_type.get()
        proto = self.protocol_var.get()
        use_sleep = self.duty_cycle_var.get()
        
        while self.running:
            self.simulation_step += 1
            time.sleep(0.1) 
            
            for node in self.nodes:
                if node.energy <= 0: continue
                if use_sleep:
                    if random.random() < 0.1: 
                        node.is_sleeping = not node.is_sleeping
                        node.update_color()
                
                if node.is_sleeping: node.consume(CONSO_SLEEP)
                else:
                    node.consume(CONSO_IDLE)
                    if "DSDV" in proto: node.consume(CONSO_ROUTING * 0.1) 

            should_send = False
            if traffic == "Régulier" and self.simulation_step % 20 == 0: should_send = True
            elif traffic == "Fort" and self.simulation_step % 5 == 0: should_send = True
            elif traffic == "Burst":
                cycle = self.simulation_step % 100
                if cycle < 20 and cycle % 2 == 0: should_send = True

            if should_send:
                alive_nodes = [n for n in self.nodes if n.energy > 0]
                if len(alive_nodes) >= 2:
                    src, dst = random.sample(alive_nodes, 2)
                    if not src.is_sleeping:
                        # Utilisation de after pour thread-safety avec Tkinter
                        self.root.after(0, lambda s=src, d=dst, p=proto: self.emit_packet(s, d, p))

            current_energy = sum(n.energy for n in self.nodes)
            self.stats.history_energy.append(current_energy)
            self.stats.time_steps.append(self.simulation_step)

    # ... (Insérer emit_packet, find_path, show_results, on_drag... du code précédent) ...
    # IMPORTANT: Pour que le code marche, il faut reprendre les méthodes emit_packet, find_path, 
    # show_results et les events souris du code précédent. Je ne les répète pas pour ne pas saturer la réponse 
    # mais ils sont identiques.
    
    def emit_packet(self, src, dst, proto):
        # (Voir code précédent - identique)
        self.stats.sent_packets += 1
        src.consume(CONSO_TX)
        wave = self.canvas.create_oval(src.x-src.radio_range, src.y-src.radio_range,
                                     src.x+src.radio_range, src.y+src.radio_range,
                                     outline="blue", width=2)
        self.root.after(200, lambda: self.canvas.delete(wave))
        path = self.find_path(src, dst)
        success = False
        if path:
            if "AODV" in proto:
                for n in self.nodes:
                    if n.energy > 0 and not n.is_sleeping: n.consume(CONSO_RX * 0.5)
            path_broken = False
            for node in path:
                if node.is_sleeping or node.energy <= 0:
                    path_broken = True
                    break
                if node != src: node.consume(CONSO_RX + CONSO_TX)
            if not path_broken:
                success = True
                coords = []
                for n in path: coords.extend([n.x, n.y])
                line = self.canvas.create_line(coords, fill="red", width=2, arrow=tk.LAST)
                self.root.after(500, lambda: self.canvas.delete(line))
                self.log(f"Transmission OK", "green")
            else: self.log(f"Echec: Nœud dort/mort", "red")
        else: self.log(f"Echec: Hors portée", "orange")

        if success: self.stats.received_packets += 1
        else: self.stats.lost_packets += 1

    def find_path(self, start, end):
        # (Voir code précédent - identique)
        queue = [[start]]
        visited = {start.id}
        while queue:
            path = queue.pop(0)
            node = path[-1]
            if node == end: return path
            for neighbor in self.nodes:
                if neighbor.id not in visited and node.distance(neighbor) <= node.radio_range:
                    visited.add(neighbor.id)
                    new_path = list(path)
                    new_path.append(neighbor)
                    queue.append(new_path)
        return None

    def show_results(self):
        # (Voir code précédent - identique)
        if not self.stats.time_steps: return
        win = tk.Toplevel(self.root)
        win.title("Résultats")
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(5, 5))
        ax1.plot(self.stats.time_steps, self.stats.history_energy, color='green')
        ax1.set_title("Énergie")
        ax2.pie([self.stats.received_packets, self.stats.lost_packets], labels=['Reçus', 'Perdus'], autopct='%1.1f%%')
        ax2.set_title("Fiabilité")
        canvas = FigureCanvasTkAgg(fig, master=win)
        canvas.draw()
        canvas.get_tk_widget().pack()

    def on_drag_start(self, event):
        # (Voir code précédent)
        item = self.canvas.find_closest(event.x, event.y)[0]
        tags = self.canvas.gettags(item)
        for tag in tags:
            if tag.startswith("n"):
                node_id = int(tag[1:])
                self.drag_data["item"] = self.nodes[node_id]
                self.canvas.itemconfig(f"range{node_id}", state='normal')
                break
    def on_drag_motion(self, event):
        # (Voir code précédent)
        node = self.drag_data["item"]
        if node:
            dx, dy = event.x - node.x, event.y - node.y
            node.x, node.y = event.x, event.y
            self.canvas.move(f"n{node.id}", dx, dy)
            self.canvas.move(f"range{node.id}", dx, dy)
    def on_drag_stop(self, event):
        # (Voir code précédent)
        node = self.drag_data["item"]
        if node: self.canvas.itemconfig(f"range{node.id}", state='hidden')
        self.drag_data["item"] = None

if __name__ == "__main__":
    root = tk.Tk()
    app = SimulatorApp(root)
    root.mainloop()
