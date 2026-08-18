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
        self.root.title("Simulateur Thèse Cédric Ramassamy - RCSF")
        self.root.geometry("1200x800")
        
        self.nodes = []
        self.stats = Statistics()
        self.running = False
        self.simulation_step = 0
        
        self.setup_ui()
        
    def setup_ui(self):
        # --- PANNEAU DE GAUCHE (Contrôles) ---
        panel = ttk.Frame(self.root, padding=10)
        panel.pack(side=tk.LEFT, fill=tk.Y)
        
        ttk.Label(panel, text="CONFIGURATION (Chap 4 & 5)", font=("Arial", 12, "bold")).pack(pady=10)
        
        # 1. Paramètres Topologie
        lb_frame = ttk.LabelFrame(panel, text="1. Topologie & Radio")
        lb_frame.pack(fill=tk.X, pady=5)
        
        self.nb_nodes_var = tk.IntVar(value=20)
        ttk.Label(lb_frame, text="Nb Nœuds:").pack()
        ttk.Scale(lb_frame, from_=5, to=50, variable=self.nb_nodes_var, orient=tk.HORIZONTAL).pack()
        
        self.range_var = tk.IntVar(value=RAYON_RADIO_DEFAULT)
        ttk.Label(lb_frame, text="Couverture Radio (px):").pack()
        ttk.Scale(lb_frame, from_=50, to=300, variable=self.range_var, orient=tk.HORIZONTAL).pack()
        
        ttk.Button(lb_frame, text="Générer Topologie (Aléatoire)", command=self.generate_random).pack(pady=5)
        ttk.Button(lb_frame, text="Générer Grille (Structurée)", command=self.generate_grid).pack(pady=5)

        # 2. Paramètres Protocoles
        proto_frame = ttk.LabelFrame(panel, text="2. Protocoles")
        proto_frame.pack(fill=tk.X, pady=5)
        
        self.protocol_var = tk.StringVar(value="AODV")
        ttk.Label(proto_frame, text="Routage:").pack()
        ttk.Combobox(proto_frame, textvariable=self.protocol_var, 
                     values=["AODV (Réactif)", "DSDV (Proactif)"]).pack()
        
        self.duty_cycle_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(proto_frame, text="Mode Sommeil (Duty Cycle)", variable=self.duty_cycle_var).pack(pady=5)

        # 3. Paramètres Application (Trafic)
        app_frame = ttk.LabelFrame(panel, text="3. Application (Trafic)")
        app_frame.pack(fill=tk.X, pady=5)
        
        self.traffic_type = tk.StringVar(value="Régulier")
        ttk.Radiobutton(app_frame, text="Régulier (Monitoring)", variable=self.traffic_type, value="Régulier").pack(anchor=tk.W)
        ttk.Radiobutton(app_frame, text="Fort Débit (Vidéo)", variable=self.traffic_type, value="Fort").pack(anchor=tk.W)
        ttk.Radiobutton(app_frame, text="Par à-coups (Burst)", variable=self.traffic_type, value="Burst").pack(anchor=tk.W)

        # Contrôles Simulation
        sim_frame = ttk.Frame(panel)
        sim_frame.pack(pady=20)
        self.btn_start = ttk.Button(sim_frame, text="▶ LANCER SIMULATION", command=self.start_simulation)
        self.btn_start.pack()
        ttk.Button(sim_frame, text="■ STOP & ANALYSE", command=self.stop_simulation).pack(pady=5)
        
        # Log
        self.log_widget = tk.Text(panel, height=10, width=30, font=("Consolas", 8))
        self.log_widget.pack(pady=10)

        # --- ZONE CENTRALE (Canvas Visuel) ---
        self.canvas = tk.Canvas(self.root, bg="white", width=600, height=800)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Gestion Drag & Drop
        self.drag_data = {"item": None, "x": 0, "y": 0}
        self.canvas.bind("<ButtonPress-1>", self.on_drag_start)
        self.canvas.bind("<B1-Motion>", self.on_drag_motion)
        self.canvas.bind("<ButtonRelease-1>", self.on_drag_stop)

    def log(self, msg):
        self.log_widget.insert(tk.END, f"> {msg}\n")
        self.log_widget.see(tk.END)

    # --- GÉNÉRATION TOPOLOGIE ---
    def generate_random(self):
        self.reset_sim()
        n = self.nb_nodes_var.get()
        r = self.range_var.get()
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        
        for i in range(n):
            x, y = random.randint(20, w-20), random.randint(20, h-20)
            self.nodes.append(Node(self.canvas, i, x, y, r))
        self.log(f"Topologie Aléatoire: {n} nœuds")

    def generate_grid(self):
        self.reset_sim()
        n = self.nb_nodes_var.get()
        r = self.range_var.get()
        cols = int(math.sqrt(n))
        gap = r * 0.8 # Pour assurer la connectivité
        
        for i in range(n):
            x = 50 + (i % cols) * gap
            y = 50 + (i // cols) * gap
            self.nodes.append(Node(self.canvas, i, x, y, r))
        self.log(f"Topologie Grille: {n} nœuds")

    def reset_sim(self):
        self.canvas.delete("all")
        self.nodes = []
        self.stats = Statistics()
        self.running = False

    # --- COEUR DE LA SIMULATION ---
    def start_simulation(self):
        if not self.nodes:
            messagebox.showwarning("Attention", "Générez d'abord des nœuds !")
            return
        self.running = True
        self.simulation_step = 0
        self.btn_start.config(state="disabled")
        threading.Thread(target=self.run_loop, daemon=True).start()

    def stop_simulation(self):
        self.running = False
        self.btn_start.config(state="normal")
        self.show_results()

    def run_loop(self):
        traffic = self.traffic_type.get()
        proto = self.protocol_var.get()
        use_sleep = self.duty_cycle_var.get()
        
        while self.running:
            self.simulation_step += 1
            time.sleep(0.1) # Vitesse simulation
            
            # 1. Gestion Énergie & Sommeil (Couche MAC)
            for node in self.nodes:
                if node.energy <= 0: continue
                
                # Simulation Duty Cycle
                if use_sleep:
                    # Aléatoire simple pour simuler la désynchronisation (thèse chap 4)
                    if random.random() < 0.1: 
                        node.is_sleeping = not node.is_sleeping
                        node.update_color()
                
                if node.is_sleeping:
                    node.consume(CONSO_SLEEP)
                else:
                    node.consume(CONSO_IDLE)
                    # Coût du protocole proactif
                    if proto == "DSDV (Proactif)":
                        node.consume(CONSO_ROUTING * 0.1) 

            # 2. Génération de Trafic (Couche Application)
            should_send = False
            if traffic == "Régulier":
                if self.simulation_step % 20 == 0: should_send = True
            elif traffic == "Fort":
                if self.simulation_step % 5 == 0: should_send = True
            elif traffic == "Burst":
                # Envoi par paquets groupés puis silence
                cycle = self.simulation_step % 100
                if cycle < 20 and cycle % 2 == 0: should_send = True

            if should_send:
                # Choisir source et dest au hasard
                alive_nodes = [n for n in self.nodes if n.energy > 0]
                if len(alive_nodes) >= 2:
                    src, dst = random.sample(alive_nodes, 2)
                    if not src.is_sleeping:
                        self.root.after(0, lambda s=src, d=dst: self.emit_packet(s, d, proto))

            # Collecte stats
            current_energy = sum(n.energy for n in self.nodes)
            self.stats.history_energy.append(current_energy)
            self.stats.time_steps.append(self.simulation_step)

    def emit_packet(self, src, dst, proto):
        """Simule l'envoi d'un paquet avec visualisation"""
        self.stats.sent_packets += 1
        src.consume(CONSO_TX)
        
        # Visualisation Onde Radio
        wave = self.canvas.create_oval(src.x-src.radio_range, src.y-src.radio_range,
                                     src.x+src.radio_range, src.y+src.radio_range,
                                     outline="blue", width=2)
        self.root.after(200, lambda: self.canvas.delete(wave))

        # Logique de Routage (Simplifiée pour la démo visuelle)
        # On vérifie si une route "physique" existe étape par étape
        path = self.find_path(src, dst)
        
        success = False
        if path:
            # Simulation du coût du protocole
            if proto == "AODV (Réactif)":
                # AODV paie cher la découverte (Inondation initiale)
                for n in self.nodes:
                    if n.energy > 0 and not n.is_sleeping:
                        n.consume(CONSO_RX * 0.5) # Coût du "Broadcast" RREQ
            
            # Vérification des nœuds endormis sur le chemin
            path_broken = False
            for node in path:
                if node.is_sleeping or node.energy <= 0:
                    path_broken = True
                    break
                # Coût de relais
                if node != src:
                    node.consume(CONSO_RX + CONSO_TX)
            
            if not path_broken:
                success = True
                # Dessin du chemin
                coords = []
                for n in path: coords.extend([n.x, n.y])
                line = self.canvas.create_line(coords, fill="red", width=2, arrow=tk.LAST)
                self.root.after(500, lambda: self.canvas.delete(line))
                self.log(f"Trafic: N{src.id} -> N{dst.id} : SUCCÈS")
            else:
                self.log(f"Trafic: N{src.id} -> N{dst.id} : ECHEC (Nœud dort/mort)")
        else:
            self.log(f"Trafic: N{src.id} -> N{dst.id} : ECHEC (Hors portée)")

        if success:
            self.stats.received_packets += 1
        else:
            self.stats.lost_packets += 1

    def find_path(self, start, end):
        """Algorithme BFS simple pour trouver si un chemin existe géographiquement"""
        queue = [[start]]
        visited = {start.id}
        
        while queue:
            path = queue.pop(0)
            node = path[-1]
            if node == end: return path
            
            # Trouver voisins géographiques
            for neighbor in self.nodes:
                if neighbor.id not in visited and node.distance(neighbor) <= node.radio_range:
                    visited.add(neighbor.id)
                    new_path = list(path)
                    new_path.append(neighbor)
                    queue.append(new_path)
        return None

    # --- RESULTATS FINAUX ---
    def show_results(self):
        if not self.stats.time_steps: return
        
        win = tk.Toplevel(self.root)
        win.title("Résultats & Classification (Chapitre 5)")
        win.geometry("800x600")
        
        # Stats textuelles
        loss_rate = 0
        if self.stats.sent_packets > 0:
            loss_rate = (self.stats.lost_packets / self.stats.sent_packets) * 100
            
        txt = (f"Paquets Envoyés: {self.stats.sent_packets}\n"
               f"Paquets Reçus: {self.stats.received_packets}\n"
               f"Paquets Perdus: {self.stats.lost_packets}\n"
               f"Taux de Perte: {loss_rate:.2f}%\n"
               f"Énergie Initiale Totale: {len(self.nodes)*ENERGIE_MAX}\n"
               f"Énergie Finale Totale: {self.stats.history_energy[-1]:.2f}")
        
        ttk.Label(win, text=txt, font=("Consolas", 12)).pack(pady=10)
        
        # Graphiques Matplotlib
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6, 5))
        
        ax1.plot(self.stats.time_steps, self.stats.history_energy, color='green')
        ax1.set_title("Consommation Énergétique du Réseau")
        ax1.set_ylabel("Joules Restants")
        
        # Pie chart pour les paquets
        ax2.pie([self.stats.received_packets, self.stats.lost_packets], 
                labels=['Reçus (Fiabilité)', 'Perdus'], autopct='%1.1f%%', 
                colors=['#4CAF50', '#F44336'])
        ax2.set_title("Fiabilité du Réseau")
        
        canvas = FigureCanvasTkAgg(fig, master=win)
        canvas.draw()
        canvas.get_tk_widget().pack()

    # --- GESTION SOURIS (DRAG & DROP) ---
    def on_drag_start(self, event):
        item = self.canvas.find_closest(event.x, event.y)[0]
        tags = self.canvas.gettags(item)
        for tag in tags:
            if tag.startswith("n"): # C'est un noeud
                node_id = int(tag[1:])
                self.drag_data["item"] = self.nodes[node_id]
                self.canvas.itemconfig(f"range{node_id}", state='normal')
                break

    def on_drag_motion(self, event):
        node = self.drag_data["item"]
        if node:
            dx = event.x - node.x
            dy = event.y - node.y
            node.x = event.x
            node.y = event.y
            self.canvas.move(f"n{node.id}", dx, dy) # Bouge corps et texte
            self.canvas.move(f"range{node.id}", dx, dy) # Bouge cercle radio

    def on_drag_stop(self, event):
        node = self.drag_data["item"]
        if node:
            self.canvas.itemconfig(f"range{node.id}", state='hidden')
        self.drag_data["item"] = None

if __name__ == "__main__":
    root = tk.Tk()
    app = SimulatorApp(root)
    root.mainloop()