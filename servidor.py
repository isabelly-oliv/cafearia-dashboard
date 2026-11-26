from flask import Flask, request
import mysql.connector

app = Flask(__name__)

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '',
    'database': 'estufa_tcc',
    'charset': 'utf8'  # <--- Adicionado para corrigir o erro
}

@app.route('/salvar', methods=['GET'])
def salvar_dados():
    temperatura = request.args.get('temp')
    umidade = request.args.get('umid')
    motor = request.args.get('motor')
    cooler = request.args.get('cooler')
    lampada = request.args.get('lampada')

    try:
        conexao = mysql.connector.connect(**db_config)
        cursor = conexao.cursor()
        
        sql = """INSERT INTO leituras (temperatura, umidade, motor, cooler, lampada) 
                 VALUES (%s, %s, %s, %s, %s)"""
        cursor.execute(sql, (temperatura, umidade, motor, cooler, lampada))
        
        conexao.commit()
        cursor.close()
        conexao.close()
        return "Salvo com sucesso!", 200
    except Exception as e:
        return f"Erro: {e}", 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)