import datetime
import hashlib
import webbrowser
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, sessionmaker, Session
import uvicorn

# ==============================================================================
# 1. CONFIGURAÇÃO DO BANCO DE DADOS
# ==============================================================================
SQLALCHEMY_DATABASE_URL = "sqlite:///./sistema_erp.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ==============================================================================
# 2. MODELOS DO BANCO DE DADOS (Tabelas)
# ==============================================================================
class Usuario(Base):
    __tablename__ = "usuarios"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    senha_hash = Column(String, nullable=False)
    perfil = Column(String, default="caixa")

class Produto(Base):
    __tablename__ = "produtos"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String, nullable=False)
    descricao = Column(String)
    preco = Column(Float, nullable=False)
    quantidade_estoque = Column(Integer, default=0)
    data_validade = Column(DateTime, nullable=True)
    lote = Column(String, nullable=True)

class MovimentacaoEstoque(Base):
    __tablename__ = "movimentacoes_estoque"
    id = Column(Integer, primary_key=True, index=True)
    produto_id = Column(Integer, ForeignKey("produtos.id"))
    tipo = Column(String, nullable=False)            
    quantidade = Column(Integer, nullable=False)
    motivo = Column(String, nullable=True)           
    # CORREÇÃO PYTHON 3.13: Substituído utcnow por timezone.utc
    data = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))

class Cliente(Base):
    __tablename__ = "clientes"
    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String, nullable=False)            
    contato = Column(String, nullable=False)         
    cpf_cnpj = Column(String, unique=True, nullable=False)

# ==============================================================================
# 3. CRIPTOGRAFIA NATIVA
# ==============================================================================
def obter_senha_hash(senha: str) -> str:
    return hashlib.sha256(senha.encode()).hexdigest()

# ==============================================================================
# 4. INICIALIZAÇÃO DA API
# ==============================================================================
app = FastAPI(title="ERP - Sistema Unificado")
Base.metadata.create_all(bind=engine)

# --- ROTAS ---
@app.post("/usuarios/cadastrar", tags=["Funcionários"])
def cadastrar_usuario(nome: str, email: str, senha: str, perfil: str, db: Session = Depends(get_db)):
    if db.query(Usuario).filter(Usuario.email == email).first():
        raise HTTPException(status_code=400, detail="E-mail já registrado.")
    novo = Usuario(nome=nome, email=email, perfil=perfil.lower(), senha_hash=obter_senha_hash(senha))
    db.add(novo)
    db.commit()
    return {"message": f"Usuário {nome} cadastrado!"}

@app.post("/produtos/cadastrar", tags=["Estoque"])
def cadastrar_produto(nome: str, preco: float, descricao: str = None, lote: str = None, dias_para_vencer: int = None, db: Session = Depends(get_db)):
    # CORREÇÃO PYTHON 3.13: Ajustado para usar fuso horário correto
    validade = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=dias_para_vencer) if dias_para_vencer else None
    novo = Produto(nome=nome, preco=preco, descricao=descricao, lote=lote, data_validade=validade)
    db.add(novo)
    db.commit()
    db.refresh(novo)
    return novo

@app.post("/estoque/movimentar", tags=["Estoque"])
def movimentar_estoque(produto_id: int, tipo: str, quantidade: int, motivo: str = "Padrão", db: Session = Depends(get_db)):
    produto = db.query(Produto).filter(Produto.id == produto_id).first()
    if not produto: 
        raise HTTPException(status_code=404, detail="Produto não encontrado.")
    
    tipo_upper = tipo.upper()
    if tipo_upper == "ENTRADA":
        produto.quantidade_estoque += quantidade
    elif tipo_upper == "SAIDA":
        if produto.quantidade_estoque < quantidade: 
            raise HTTPException(status_code=400, detail="Estoque insuficiente.")
        produto.quantidade_estoque -= quantidade  # CORREÇÃO: Corrigido de 'quantity' para 'quantidade'
    else:
        raise HTTPException(status_code=400, detail="Use ENTRADA ou SAIDA.")
        
    db.add(MovimentacaoEstoque(produto_id=produto_id, tipo=tipo_upper, quantidade=quantidade, motivo=motivo))
    db.commit()
    return {"message": "Estoque atualizado!", "atual": produto.quantidade_estoque}

@app.post("/clientes/cadastrar", tags=["Clientes"])
def cadastrar_cliente(nome: str, contato: str, cpf_cnpj: str, db: Session = Depends(get_db)):
    if db.query(Cliente).filter(Cliente.cpf_cnpj == cpf_cnpj).first(): 
        raise HTTPException(status_code=400, detail="CPF/CNPJ já existe.")
    novo = Cliente(nome=nome, contato=contato, cpf_cnpj=cpf_cnpj)
    db.add(novo)
    db.commit()
    return {"message": "Cliente cadastrado!"}

@app.get("/produtos/listar", tags=["Consultas"])
def listar(db: Session = Depends(get_db)):
    return db.query(Produto).all()

# ==============================================================================
# 5. EXECUÇÃO AUTOMÁTICA
# ==============================================================================
if __name__ == "__main__":
    webbrowser.open("http://127.0.0.1:8000/docs")
    # CORREÇÃO: Passando o objeto 'app' diretamente para evitar erros com o nome do arquivo .py
    uvicorn.run(app, host="127.0.0.1", port=8000)