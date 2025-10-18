from flask import Flask,render_template,flash,redirect,url_for,session,logging,request
from flask_mysqldb import MySQL
from wtforms import Form,StringField,TextAreaField,PasswordField,validators
from passlib.hash import sha256_crypt
import os
import MySQLdb
from werkzeug.utils import secure_filename
from functools import wraps #decoratorda kulllanacağımız yapı
#-------------------------------------------------------------------------------------------------------------------------------
#kullanıcı giriş decorator'ı
#şimdi burada decorator kullanma amacımız önceden kullanıcı giriş yapmadan da url kısmına /dashboard yazarak gidebiliyordu
# bunu engellemiş olduk artık giriş yapmadan oraya url ye de yazsa ulaşamayacak güvenlik için çok önemli 
#aşağıda dashboard da çağırdık bu decorator u zaten 
#Ve bunu istediğin sayfa için kullanabilirsin.
#decoratorunu bir defa yazıyorsun istediğin yerde kullanıyorsun
#yani bu işlemi session kontrolü ile de yapabildin ama bu sefer de istediğin her sayfa için session kontrolü yapman gerekirdi
#çok büyük projen olduğunu düsünürsen sıkıntılı ve sacma olurdu. O yüzden bunu kullanmak her halükarda daha iyi.

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "logged_in" in session:
            return f(*args, **kwargs)
        else:
            flash("Bu sayfayı görüntülemek için lütfen giriş yapın","danger")
            return redirect(url_for("login"))
    return decorated_function

#-------------------------------------------------------------------------------------------------------------------------------

#Kullanıcı Kayıt Formu
class RegisterForm(Form):
    name = StringField("İsim Soyisim",validators=[validators.Length(min=4,max=25)])
    username=StringField("Kullanıcı Adı",validators=[validators.Length(min=5,max=35)])
    email=StringField("Email Adresi",validators=[validators.Email(message="Lütfen Geçerli bi Email Adresi Girin...")])
    password=PasswordField("Parola:",validators=[
        validators.DataRequired(message="Lütfen bir parola belirleyin."),
        validators.EqualTo(fieldname="confirm",message="Parolanız uyuşmuyor")
        
        ])
    confirm=PasswordField("Parola Doğrula")


class LoginForm(Form):
    username=StringField("Kullanıcı adı")
    password=PasswordField("Parola")


app=Flask(__name__)
app.secret_key="ybblog"

app.config["MYSQL_HOST"] = "localhost"
app.config["MYSQL_USER"] = "root"
app.config["MYSQL_PASSWORD"] = ""
app.config["MYSQL_DB"] = "ybblog"
app.config["MYSQL_CURSORCLASS"]="DictCursor"


mysql=MySQL(app)
@app.route("/")
def index():
   
    return render_template("index.html")
@app.route("/about")
def about():
    return render_template("about.html")

#Makale Sayfası
@app.route("/articles")
def articles():
    cursor=mysql.connection.cursor()
    
    sorgu="SELECT * FROM  articles"

    result=cursor.execute(sorgu)
    if result > 0 :
        articles=cursor.fetchall()
        return render_template("articles.html",articles=articles)

    else:
        return render_template("articles.html")

@app.route("/dashboard")
@login_required #bak decoratoru burada kullandık iste yukarıda oluşturduk burada kullandık. Ve bunu istediğin sayfa için kullanabilirsin.
def dashboard():
    cursor=mysql.connection.cursor()
    sorgu="SELECT * FROM  articles WHERE author = %s"
    result=cursor.execute(sorgu,(session["username"],))

    if result > 0:
        articles=cursor.fetchall()
        return render_template("dashboard.html",articles=articles)

    else:
        return render_template("dashboard.html")


#Profil Sayfası
@app.route("/Profile/<string:username>",methods=["GET","POST"])
@login_required
def Profile(username):
    cursor=mysql.connection.cursor()
    sorgu="SELECT about,profile_image FROM users WHERE username=%s"
    cursor.execute(sorgu,(session["username"],))
    result=cursor.fetchone()
    about=result["about"] if result else ""
    profile_image = result["profile_image"] if result and result["profile_image"] else "default.png"

    return render_template("Profile.html",about=about,profile_image=profile_image)

#Profil resmi için
UPLOAD_FOLDER = "static/profile_images"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

#Profil Düzenleme
@app.route("/edit_profile/<string:username>", methods=["GET","POST"])
@login_required
def edit_profile(username):
    if username != session["username"]:
        flash("Bu profili düzenleme yetkiniz yok!", "danger")
        return redirect(url_for("Profile"))

    cursor = mysql.connection.cursor()
    cursor.execute("SELECT about, profile_image FROM users WHERE username=%s", (username,))
    result = cursor.fetchone()

    about = result.get("about", "") if result else ""
    profile_image = result.get("profile_image", "default.png") if result else "default.png"

    if request.method == "POST":
        about = request.form.get("about")
        file = request.files.get("profile_image")

        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            save_path = os.path.join(app.root_path, "static/profile_images", filename)
            file.save(save_path)
            profile_image = filename  # güncellenmiş dosya adı
            cursor.execute("UPDATE users SET about=%s, profile_image=%s WHERE username=%s",
                           (about, filename, username))
        else:
            cursor.execute("UPDATE users SET about=%s WHERE username=%s", (about, username))

        mysql.connection.commit()
        flash("Profil güncellendi!", "success")
        return redirect(url_for("Profile"))

    return render_template("edit_profile.html", about=about, profile_image=profile_image)


@app.route("/author_profile/<string:username>")
@login_required
def author_profile(username):
    cursor = mysql.connection.cursor()

    # Kullanıcıyı çek
    cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
    user = cursor.fetchone()

    if not user:
        flash("Kullanıcı bulunamadı!", "danger")
        return redirect(url_for("index"))

    # Kullanıcı bulundu, verilerini al
    about = user.get("about", "")
    profile_image = user.get("profile_image") if user.get("profile_image") else "default.png"

    return render_template("author_profile.html", about=about, profile_image=profile_image, user=user)





#Kayıt Olma
@app.route("/register",methods=["GET","POST"])
def register():
    form=RegisterForm(request.form)

    if request.method=="POST" and form.validate():
        name=form.name.data
        username=form.username.data
        email=form.email.data
        password=sha256_crypt.encrypt(form.password.data)

        cursor=mysql.connection.cursor()

        sorgu="INSERT INTO users(name,email,username,password) VALUES(%s,%s,%s,%s)"

        cursor.execute(sorgu,(name,email,username,password))
        mysql.connection.commit()

        cursor.close()
        flash("Başarıyla Kayıt oldunuz...","success")


        return redirect(url_for("login"))
    else:
     return render_template("register.html",form=form)
    
#Login işlemi
@app.route("/login",methods=["GET","POST"])
def login():
    form=LoginForm(request.form)
    if request.method=="POST":
        username=form.username.data
        passwod_entered=form.password.data
        
        cursor=mysql.connection.cursor()
        sorgu="SELECT * FROM users WHERE username = %s"

        result = cursor.execute(sorgu,(username,))

        if result > 0 :
            data = cursor.fetchone()
            real_password = data["password"]
            if sha256_crypt.verify(passwod_entered,real_password):
                flash("Başarıyla Giriş Yaptınız","success")
                session["logged_in"] = True
                session["username"] = username

                return redirect(url_for("index"))
            else:
                flash("Parolanızı Yanlış Girdiniz","danger")
                return redirect(url_for("login"))
        else:
            flash("Böyle bir kullanıcı bulunmuyor.","danger")
            return  redirect(url_for("login"))

    return render_template("login.html",form=form)


#Detay Sayfası
@app.route("/article/<string:id>")
def article(id):
    cursor=mysql.connection.cursor()
    sorgu="SELECT * FROM articles WHERE id= %s"
    
    result=cursor.execute(sorgu,(id,))

    if result > 0 :
        article=cursor.fetchone()
        return render_template("article.html",article=article)
    
    else:
        return render_template("article.html")






#Logout işlemi
@app.route("/logout")
def logout():
    session.clear()
    flash("Çıkış Yaptınız.","success")
    return redirect(url_for("index"))
    
#Makale ekleme
@app.route("/addarticle",methods=["GET","POST"])
def addarticle():
    form=ArticleForm(request.form)
    if request.method=="POST" and form.validate():
        title=form.title.data
        content=form.content.data

        cursor=mysql.connection.cursor()

        sorgu="INSERT INTO articles(title,author,content)  VALUES(%s,%s,%s)"
        
        cursor.execute(sorgu,(title,session["username"],content))
        mysql.connection.commit()

        cursor.close()

        flash("Makale Başarıyla Eklendi","success")

        return redirect(url_for("dashboard"))
    

    return render_template("addarticle.html",form=form)

#Makale Silme
@app.route("/delete/<string:id>")
@login_required
def delete(id):
    cursor=mysql.connection.cursor()
    
    sorgu="SELECT * FROM  articles WHERE author= %s AND id= %s"

    result=cursor.execute(sorgu,(session["username"],id))

    if result > 0 :
        sorgu2=" DELETE FROM articles WHERE id=%s"

        cursor.execute(sorgu2,(id,))
        
        mysql.connection.commit()
    
        return redirect(url_for("dashboard"))        

    else:
        flash("Böyle bir makale yok veya bu işleme yetkiniz yok.","danger")

        return redirect(url_for("index"))



#Makale Güncelleme
@app.route("/edit/<string:id>",methods = ["GET","POST"])
@login_required
def update(id):
    if request.method == "GET":
        cursor=mysql.connection.cursor()

        sorgu="SELECT * FROM articles WHERE id = %s AND author = %s"

        result=cursor.execute(sorgu,(id,session["username"]))

        if result == 0:
            flash("Böyle bir makale yok veya buna yetkiniz yok.","danger")

            return redirect(url_for("index"))
        else:
            article = cursor.fetchone()
            form= ArticleForm()

            form.title.data = article["title"]
            form.content.data= article["content"]

            return render_template("update.html",form=form)


    else:
        #POST REQUEST KISMI
        form=ArticleForm(request.form)

        newTitle=form.title.data
        newContent=form.content.data

        sorgu2="UPDATE articles SET title = %s , content= %s WHERE id = %s"

        cursor=mysql.connection.cursor()
        cursor.execute(sorgu2,(newTitle,newContent,id))

        mysql.connection.commit()
        flash("Makale başarıyla güncellendi.","success")
        return redirect(url_for("dashboard"))


#Makale Form
class ArticleForm(Form):
     title=StringField("Makale Başlığı",validators=[validators.Length(min=5,max=100)])
     content=TextAreaField("Makale İçeriği",validators=[validators.Length(min=10)])

#Arama URL
@app.route("/search",methods=["GET","POST"])
def search():
    if request.method=="GET":
        return redirect(url_for("index"))
    else:
        keyword = request.form.get("keyword")

        cursor=mysql.connection.cursor()

        sorgu="SELECT * FROM articles WHERE title LIKE '%" + keyword +"%'" 

        result=cursor.execute(sorgu)

        if result == 0:
            flash("Aranan kelimeye uygun makale bulunamadı..","warning")

            return redirect(url_for("articles"))
        
        else:
            articles=cursor.fetchall()

            return render_template("articles.html",articles=articles)


if __name__ == "__main__":
    app.run(debug=True)