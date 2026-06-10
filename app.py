from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_cors import CORS
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Postavljanje baze podataka
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+pymysql://root:@localhost/aup1'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
migrate = Migrate(app, db)

# ==================== MODELI (TABLICE) ====================

class Trener(db.Model):
    __tablename__ = 'treneri'
    id = db.Column(db.Integer, primary_key=True)
    ime = db.Column(db.String(50), nullable=False)
    prezime = db.Column(db.String(50), nullable=False)
    specijalizacija = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    
    # Relacija: Jedan trener može imati više upisanih članarina
    upisi = db.relationship('UpisClanarina', backref='trener', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'ime': self.ime,
            'prezime': self.prezime,
            'specijalizacija': self.specijalizacija,
            'email': self.email
        }

class Clan(db.Model):
    __tablename__ = 'clanovi'
    id = db.Column(db.Integer, primary_key=True)
    ime = db.Column(db.String(50), nullable=False)
    prezime = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    datum_upisa = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relacija: Jedan član može imati više upisanih članarina kroz vrijeme
    upisi = db.relationship('UpisClanarina', backref='clan', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'ime': self.ime,
            'prezime': self.prezime,
            'email': self.email,
            'datum_upisa': self.datum_upisa.strftime('%Y-%m-%d')
        }

class Paket(db.Model):
    __tablename__ = 'paketi'
    id = db.Column(db.Integer, primary_key=True)
    naziv = db.Column(db.String(100), nullable=False)  # npr. Mjesečna, Godišnja
    cijena = db.Column(db.Float, nullable=False)
    trajanje_dana = db.Column(db.Integer, nullable=False)  # npr. 30, 365
    
    # Relacija: Jedan paket se može naći na više upisanih članarina
    upisi = db.relationship('UpisClanarina', backref='paket', lazy=True)

    def to_dict(self):
        return {
            'id': self.id,
            'naziv': self.naziv,
            'cijena': self.cijena,
            'trajanje_dana': self.trajanje_dana
        }

class UpisClanarina(db.Model):
    __tablename__ = 'upisi_clanarina'
    id = db.Column(db.Integer, primary_key=True)
    
    # Strani ključevi (Foreign Keys) koji povezuju ostale tablice
    clan_id = db.Column(db.Integer, db.ForeignKey('clanovi.id'), nullable=False)
    paket_id = db.Column(db.Integer, db.ForeignKey('paketi.id'), nullable=False)
    trener_id = db.Column(db.Integer, db.ForeignKey('treneri.id'), nullable=True) # Može biti NULL ako vježba sam
    
    datum_aktivacije = db.Column(db.DateTime, default=datetime.utcnow)
    vrijedi_do = db.Column(db.DateTime, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'clan_id': self.clan_id,
            'clan_ime_prezime': f"{self.clan.ime} {self.clan.prezime}" if self.clan else "Nepoznato",
            'paket_id': self.paket_id,
            'paket_naziv': self.paket.naziv if self.paket else "Nepoznato",
            'trener_id': self.trener_id,
            'trener_ime_prezime': f"{self.trener.ime} {self.trener.prezime}" if self.trener else "Bez trenera",
            'datum_aktivacije': self.datum_aktivacije.strftime('%Y-%m-%d'),
            'vrijedi_do': self.vrijedi_do.strftime('%Y-%m-%d')
        }

# Početna ruta za test
@app.route('/')
def home():
    return jsonify({"poruka": "Backend za teretanu radi uspješno!"})
# ==================== CRUD RUTE ZA TRENERA ====================

# 1. READ (Dohvat svih trenera s backend pretragom i paginacijom - ZA OCJENU 5!)
@app.route('/api/treneri', methods=['GET'])
def get_treneri():
    # Pokupimo parametre iz URL-a (ako ih ima)
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 5, type=int) # defaultno 5 po stranici

    # Osnovni upit u bazu
    query = Trener.query

    # Ako je poslan pojam za pretragu, filtriramo po imenu, prezimenu ili specijalizaciji
    if search:
        query = query.filter(
            (Trener.ime.like(f"%{search}%")) | 
            (Trener.prezime.like(f"%{search}%")) |
            (Trener.specijalizacija.like(f"%{search}%"))
        )

    # Izvršavamo paginaciju na backendu
    paginated_data = query.paginate(page=page, per_page=per_page, error_out=False)

    return jsonify({
        'treneri': [t.to_dict() for t in paginated_data.items],
        'total': paginated_data.total,      # Ukupan broj zapisa (važno za frontend paginaciju!)
        'pages': paginated_data.pages,      # Ukupan broj stranica
        'current_page': paginated_data.page # Trenutna stranica
    })

# 2. READ SINGLE (Dohvat jednog trenera po ID-u - ZA OCJENU 4!)
@app.route('/api/treneri/<int:id>', methods=['GET'])
def get_trener(id):
    trener = Trener.query.get_or_404(id)
    return jsonify(trener.to_dict())

# 3. CREATE (Dodavanje novog trenera)
@app.route('/api/treneri', methods=['POST'])
def create_trener():
    data = request.json
    
    # Osnovna validacija 
    if not data or 'ime' not in data or 'prezime' not in data or 'email' not in data or 'specijalizacija' not in data:
        return jsonify({"greska": "Sva polja su obavezna!"}), 400

    novi_trener = Trener(
        ime=data['ime'],
        prezime=data['prezime'],
        specijalizacija=data['specijalizacija'],
        email=data['email']
    )
    
    try:
        db.session.add(novi_trener)
        db.session.commit()
        
        # Umjesto to_dict() ručno vraćamo JSON da budemo 100% sigurni da radi
        return jsonify({
            "id": novi_trener.id,
            "ime": novi_trener.ime,
            "prezime": novi_trener.prezime,
            "specijalizacija": novi_trener.specijalizacija,
            "email": novi_trener.email
        }), 201
        
    except Exception as e:
        db.session.rollback()
        # Ispisat ćemo stvarnu grešku u terminalu da je ti i ja vidimo!
        print("STVARNA GREŠKA NA BACKENDU:", str(e))
        return jsonify({"greska": f"Greška na backendu: {str(e)} "}), 400
    
# 4. UPDATE (Uređivanje postojećeg trenera)
@app.route('/api/treneri/<int:id>', methods=['PUT'])
def update_trener(id):
    trener = Trener.query.get_or_404(id)
    data = request.json

    trener.ime = data.get('ime', trener.ime)
    trener.prezime = data.get('prezime', trener.prezime)
    trener.specijalizacija = data.get('specijalizacija', trener.specijalizacija)
    trener.email = data.get('email', trener.email)

    try:
        db.session.commit()
        return jsonify(trener.to_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({"greska": "Greška pri ažuriranju ili email već postoji!"}), 400

# 5. DELETE (Brisanje trenera)
@app.route('/api/treneri/<int:id>', methods=['DELETE'])
def delete_trener(id):
    trener = Trener.query.get_or_404(id)
    try:
        db.session.delete(trener)
        db.session.commit()
        return jsonify({"poruka": "Trener uspješno obrisan!"})
    except Exception as e:
        db.session.rollback()
        return jsonify({"greska": "Nemoguće obrisati trenera jer je povezan s članarinom!"}), 400
# ==================== CRUD RUTE ZA ČLANOVE ====================

@app.route('/api/clanovi', methods=['GET'])
def get_clanovi():
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 5, type=int)

    query = Clan.query
    if search:
        query = query.filter((Clan.ime.like(f"%{search}%")) | (Clan.prezime.like(f"%{search}%")) | (Clan.email.like(f"%{search}%")))

    paginated_data = query.paginate(page=page, per_page=per_page, error_out=False)
    return jsonify({
        'clanovi': [c.to_dict() for c in paginated_data.items],
        'total': paginated_data.total,
        'pages': paginated_data.pages,
        'current_page': paginated_data.page
    })

@app.route('/api/clanovi', methods=['POST'])
def create_clan():
    data = request.json
    if not data or 'ime' not in data or 'prezime' not in data or 'email' not in data:
        return jsonify({"greska": "Sva polja su obavezna!"}), 400

    novi_clan = Clan(ime=data['ime'], prezime=data['prezime'], email=data['email'])
    try:
        db.session.add(novi_clan)
        db.session.commit()
        return jsonify(novi_clan.to_dict()), 201
    except:
        db.session.rollback()
        return jsonify({"greska": "Email već postoji!"}), 400

@app.route('/api/clanovi/<int:id>', methods=['DELETE'])
def delete_clan(id):
    clan = Clan.query.get_or_404(id)
    try:
        db.session.delete(clan)
        db.session.commit()
        return jsonify({"poruka": "Član uspješno obrisan!"})
    except:
        db.session.rollback()
        return jsonify({"greska": "Nemoguće obrisati člana jer ima aktivnu članarinu!"}), 400


# ==================== CRUD RUTE ZA PAKETE (ČLANARINE) ====================

@app.route('/api/paketi', methods=['GET'])
def get_paketi():
    paketi = Paket.query.all()
    return jsonify([p.to_dict() for p in paketi])

@app.route('/api/paketi', methods=['POST'])
def create_paket():
    data = request.json
    if not data or 'naziv' not in data or 'cijena' not in data or 'trajanje_dana' not in data:
        return jsonify({"greska": "Sva polja su obavezna!"}), 400

    novi_paket = Paket(naziv=data['naziv'], cijena=data['cijena'], trajanje_dana=data['trajanje_dana'])
    db.session.add(novi_paket)
    db.session.commit()
    return jsonify(novi_paket.to_dict()), 201


# ==================== RUTE ZA UPIS ČLANARINA (RELACIJSKA TABLICA - OCJENA 5) ====================

@app.route('/api/upisi', methods=['GET'])
def get_upisi():
    upisi = UpisClanarina.query.all()
    return jsonify([u.to_dict() for u in upisi])

@app.route('/api/upisi', methods=['POST'])
def create_upis():
    data = request.json
    if not data or 'clan_id' not in data or 'paket_id' not in data:
        return jsonify({"greska": "Član i paket su obavezni!"}), 400

    # Automatski izračunaj do kada vrijedi članarina na osnovu izabranog paketa
    paket = Paket.query.get(data['paket_id'])
    if not paket:
        return jsonify({"greska": "Paket ne postoji!"}), 404

    from datetime import timedelta
    vrijedi_do_datum = datetime.utcnow() + timedelta(days=paket.trajanje_dana)

    novi_upis = UpisClanarina(
        clan_id=data['clan_id'],
        paket_id=data['paket_id'],
        trener_id=data.get('trener_id'), # Može biti i prazno (NULL) ako vježba sam
        vrijedi_do=vrijedi_do_datum
    )

    db.session.add(novi_upis)
    db.session.commit()
    return jsonify(novi_upis.to_dict()), 201
if __name__ == '__main__':
    app.run(debug=True)