from flask import Flask,request,redirect,url_for,render_template,jsonify,session,make_response,flash
from otp import genotp
from cmail import sendmail
from stoken import endata,dndata
import mysql.connector
from flask_bcrypt import Bcrypt
from flask_session import Session
from werkzeug.utils import secure_filename
import os
import pdfkit
import re
import razorpay
mydb=mysql.connector.connect(user='root',password='vamsi123',host='localhost',db='ecom24db')
BASE_DIR=os.path.abspath(os.path.dirname(__file__))
print(BASE_DIR)
# ALLOWED_EXTENSION={'png','jpeg','jpg','webp','gif'}
UPLOAD_FOLDER=os.path.join(BASE_DIR,'static','uploads')
ALLOWED_EXTENSIONS={"png",'jpeg',"jpg",'webp','gif'}
MAX_CONTENT_LENGTH=6*1024*1024
os.makedirs(UPLOAD_FOLDER,exist_ok=True)
client= razorpay.Client(auth=("rzp_test_SvX4Kevc36OfpP","wTagj98TooEr9hYX2o23Hi0I"))
app=Flask(__name__)
app.secret_key='vamsi123' 
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH
bcrypt = Bcrypt(app)
app.config['SESSION_TYPE']='filesystem'  # Session data stored in local files.
Session(app)
@app.route('/')
def index():
    return render_template('welcome.htm')

@app.route('/home')
def home():
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items')
        allitemsdata=cursor.fetchall()
        cursor.close()
    except Exception as e:
            print(e)
            flash('Could not fetch item details')
            return redirect(url_for('home'))
    else:
        return render_template('index.htm',allitemsdata=allitemsdata)
@app.route('/admincreate',methods=['GET','POST'])
def admincreate():
    if request.method=='POST':
        admin_username=request.form['username']
        admin_email=request.form['email']
        admin_password=request.form['password']
        admin_address=request.form['address']
        admin_agree=request.form['agree']
        gotp=genotp() #generates dynamic otp
        admin_data={'admin_username':admin_username,'admin_email':admin_email,'admin_password':admin_password,'admin_address':admin_address,'admin_agree':admin_agree,'admin_otp':gotp}
        subject=f"Admin OTP verify"
        body=f"Use the OTP :{gotp}"
        send_mail(to=admin_email,subject=subject,body=body)
        flash('otp has been sent to given mail')
        return redirect(url_for('adminotpverify',serverdata=endata(admin_data)))
    return render_template('admincreate.htm')
@app.route('/adminotpverify/<serverdata>',methods=['GET','POST'])
def adminotpverify(serverdata):
    if request.method=='POST':
        adminotp=request.form['otp']
        try:
            d_data=dndata(serverdata)
        except Exception as e:
            print(e)
            flash('could not verify details')
            return redirect(url_for('admincreate'))
        if adminotp==d_data['admin_otp']:
            hash_password=bcrypt.generate_password_hash(d_data['admin_password'])
            print(hash_password)
            try:
                cursor=mydb.cursor(buffered=True)
                cursor.execute('insert into admindata(adminid,admin_username,admin_useremail,admin_password,admin_address,admin_agree) values(uuid_to_bin(uuid()),%s,%s,%s,%s,%s)',[d_data['admin_username'],d_data['admin_email'],hash_password,d_data['admin_address'],d_data['admin_agree']])
                mydb.commit()
                cursor.close()
            except Exception as e:
                print(e)
                flash('Could not store details')
                return redirect(url_for('adminotpverify',serverdata=serverdata))
            else:
                flash('admin registration successfull')
                return redirect(url_for('adminlogin'))
        else:
            flash('OTP was wrong')
            return redirect(url_for('adminotpverify',serverdata=serverdata))
    return render_template('adminotp.htm')
@app.route('/adminlogin',methods=['GET','POST'])
def adminlogin():
    if request.method=='POST':
        login_email=request.form['email']
        login_password=request.form['password']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(admin_useremail) from admindata where admin_useremail=%s',[login_email])
            count_email=cursor.fetchone()
            if count_email:
                if count_email[0]==1:
                    cursor.execute('select admin_password from admindata where admin_useremail=%s',[login_email])
                    stored_password=cursor.fetchone()
                    if bcrypt.check_password_hash(stored_password[0],login_password):
                        session['admin']=login_email
                        return redirect(url_for('admindashboard'))
                    else:
                        flash('password is wrong')
                        return redirect(url_for('adminlogin'))
                elif count_email[0]==0:
                    flash('email not found')
                    return redirect(url_for('adminlogin'))
            else:
                flash('could not verfiy email')
                return redirect(url_for('adminlogin'))
        except Exception as e:
            print(e)
            flash('could not verify adminlogin')
            return redirect(url_for('adminlogin'))
    return render_template('adminlogin.htm')
@app.route('/admindashboard')
def admindashboard():
    if not session.get('admin'):
        flash('login to access dashboard')
        return redirect(url_for('adminlogin'))
    return render_template('adminpanel.htm')
def allowed_file(filename:str)->bool:
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS
@app.route('/additem',methods=['GET','POST'])
def additem():
    if not session.get('admin'):
        flash('login to access this page')
        return redirect(url_for('adminlogin'))
    if request.method=='POST':
        item_name = request.form['title']
        item_description = request.form['Description']
        item_about = request.form['About_item']
        item_quantity = request.form['quantity']
        item_price = request.form['price']
        item_category = request.form['category']
        item_imagedata = request.files['file']
        imagename=item_imagedata.filename
        if item_imagedata and imagename:
            if not allowed_file(imagename):
                flash('File type not allowed.Plz give png,jpg,jpeg,webp,gif')
                return redirect(url_for('additem'))
            orig_secure = secure_filename(imagename)
            ext = os.path.splitext(orig_secure)[1]
            filename = str(genotp()) + ext
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            try:
                item_imagedata.save(save_path)
            except Exception as e:
                print(e)
                flash('could not save file')
                return redirect(url_for('additem'))
            #db connection 
            try:
                cursor = mydb.cursor(buffered=True)
                cursor.execute('select bin_to_uuid(adminid) from admindata where admin_useremail=%s',[session['admin']])
                added_by = cursor.fetchone()
                if added_by:
                    cursor.execute('''insert into items(itemid,item_name,item_description,item_about,item_quantity,item_price,item_category,item_filename,added_by)values(uuid_to_bin(uuid()),%s,%s,%s,%s,%s,%s,%s,uuid_to_bin(%s))''',[item_name,item_description,item_about,item_quantity,item_price,item_category,filename,added_by[0]])
                    mydb.commit()
                    cursor.close()
            except Exception as e:
                print(e)
                flash('could not add item to database')
                if save_path:
                    os.remove(save_path)
                return redirect(url_for('additem'))
            else:
                flash('Item added successfully')
    return render_template('additem.htm')
@app.route('/viewallitems')
def viewallitems():
    if not session.get('admin'):
        flash('To access admin dashboard pls login')
        return redirect(url_for('adminlogin'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select adminid from admindata where admin_useremail=%s',[session.get('admin')])
        added_by=cursor.fetchone()
        if added_by:
            cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items where added_by=%s',[added_by[0]])
            allitemsdata=cursor.fetchall()
            cursor.close()
        else:
            flash('user not found')
            return redirect(url_for('admindashboard'))
    except Exception as e:
        print(e)
        flash('Could not fetch items details')
        return redirect(url_for('admindashboard'))
    else:
        return render_template('viewall_items.htm',allitemsdata=allitemsdata)
@app.route('/viewitem/<itemid>')
def viewitem(itemid):
    if not session.get('admin'):
        flash('To access admin dashboard pls login')
        return redirect(url_for('adminlogin'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select adminid from admindata where admin_useremail=%s',[session.get('admin')])
        added_by=cursor.fetchone()
        if added_by:
            cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items where added_by=%s and itemid=uuid_to_bin(%s)',[added_by[0],itemid])
            itemdata=cursor.fetchone()
            cursor.close()
        else:
            flash('user not found')
            return redirect(url_for('admindashboard'))
    except Exception as e:
        print(e)
        flash('Could not fetch items details')
        return redirect(url_for('admindashboard'))
    else:
        return render_template('view_item.htm',itemdata=itemdata)
@app.route('/deleteitem/<itemid>')
def deleteitem(itemid):
    if not session.get('admin'):
        flash('to access admin dashboard pls login')
        return redirect(url_for('adminlogin'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select adminid from admindata where admin_useremail=%s',[session.get('admin')])
        added_by=cursor.fetchone()
        if not added_by:
            flash('user not found')
            return redirect(url_for('viewallitems'))
        userid=added_by[0]
        cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items where added_by=%s and itemid=uuid_to_bin(%s)',[added_by[0],itemid])
        itemdata=cursor.fetchone() 
        if not itemdata:
            flash('could not fetch itemdata')
            return redirect(url_for('viewallitems'))
        img_name=itemdata[7]
        cursor.execute('delete from items where added_by=%s and itemid=uuid_to_bin(%s)',[userid,itemid])
        mydb.commit()
        cursor.close()
    except Exception as e:
        mydb.rollback()
        app.logger.exeception(f'DB delete fail:{e}')
        return redirect(url_for('viewallitems'))
    try:
        filepath=os.path.join(app.config['UPLOAD_FOLDER'],img_name)
        if filepath:
            os.remove(filepath)
    except Exception as e:
        mydb.rollback()
        app.logger.warning(f'file deletion failed:{e}')
        return redirect(url_for('viewallitems'))
    flash('item deleted successfully')
    return redirect(url_for('viewallitems'))
@app.route('/updateitem/<itemid>',methods=['GET','POST'])
def updateitem(itemid):
    if not session.get('admin'):
        flash('To access dashboard pls Login')
        return redirect(url_for('adminlogin'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select adminid from admindata where admin_useremail=%s',[session.get('admin')])
        added_by=cursor.fetchone()
        if added_by:
            cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items where added_by=%s and itemid=uuid_to_bin(%s)',[added_by[0],itemid])
            itemdata=cursor.fetchone()
            cursor.close()
        else:
            flash('user not found')
            return redirect(url_for(admindashboard))
    except Exception as e:
            print(e)
            flash('Could not fetch item details')
            return redirect(url_for('admindashboard'))
    else:
        if request.method=='POST':
            updateditem_name=request.form['title']
            updateditem_description=request.form['Description']
            updateditem_about=request.form['About_item']
            updateditem_quantity=request.form['quantity']
            updateditem_price=request.form['price']
            updateditem_category=request.form['category']
            updateditem_imagedata=request.files['file']
            updatedimagename=updateditem_imagedata.filename
            print(updatedimagename)
            print(request.form)
            if updatedimagename=='':
                print(itemdata)
                filename=itemdata[7]
            else:
                if updateditem_imagedata and updatedimagename:
                    if not allowed_file(updatedimagename):
                        flash('File type is not allowed. pls give png,jpg,jpeg,gif,webp')
                        return redirect(url_for('additem'))
                    orig_secure=secure_filename(updatedimagename)
                    ext=os.path.splitext(orig_secure)[1]
                    filename=genotp()+ext
                    save_path=os.path.join(app.config['UPLOAD_FOLDER'],filename)
                    try:
                        updateditem_imagedata.save(save_path)
                        if itemdata[7]:
                            remove_path=os.path.join(app.config['UPLOAD_FLODER'],itemdata[7])
                            os.remove(remove_path)
                    except Exception as e:
                        print(e)
                        flash('Could not save file data')
                        return redirect(url_for('updateitem',itemid=itemid)) 
            try:
                cursor=mydb.cursor(buffered=True)
                cursor.execute('select adminid from admindata where admin_useremail=%s',[session.get('admin')])
                added_by=cursor.fetchone()
                if added_by:
                    cursor.execute('update items set item_name=%s,item_description=%s,item_about=%s,item_price=%s,item_quantity=%s,item_category=%s,item_filename=%s where added_by=%s and itemid=uuid_to_bin(%s)',[updateditem_name,updateditem_description,updateditem_about,updateditem_price,updateditem_quantity,updateditem_category,filename,added_by[0],itemid])
                    mydb.commit()
                    cursor.close()
            except Exception as e:
                print(e)
                flash('Could not store item details')
                
                return redirect(url_for('updateitem',itemid=itemid))
            else:
                flash('Item added sucessfully')
                return redirect(url_for('updateitem',itemid=itemid))
        return render_template('updateitem.htm',itemdata=itemdata)
@app.route('/adminupdateprofile',methods=['GET','POST'])
def adminprofileupdate():
    if not session.get('admin'):
        flash('to access admin dashboard pls login')
        return redirect(url_for('adminlogin'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select adminid,admin_username,admin_address,admin_phone,adminimg from admindata where admin_useremail=%s',[session.get('admin')])
        admin_data=cursor.fetchone()
    except Exception as e:
        print(e)
        flash('could not fetch admin details')
        return redirect(url_for('admindashboard'))
    else:
        if request.method=='POST':
            update_username=request.form['adminname']
            update_address=request.form['address']
            update_phonenumber=request.form['ph_no']
            updated_profiledata=request.files['file']
            print(updated_profiledata)
            filename=updated_profiledata.filename
            if filename=='' and filename==None:
                filename=admin_data[4]
            else:
                if updated_profiledata and filename:
                    if not allowed_file(filename):
                        flash('File type is not allowed. pls give png,jpg,jpeg,webp')
                        return redirect(url_for('adminprofileupdate'))
                    orig_secure=secure_filename(filename)
                    ext=os.path.splitext(orig_secure)[1]
                    filename=genotp()+ext
                    save_path=os.path.join(app.config['UPLOAD_FOLDER'],filename)
                    try:
                        updated_profiledata.save(save_path)
                        if admin_data[4]:
                            remove_path=os.path.join(app.config['UPLOAD_FOLDER'],admin_data[4])
                            os.remove(remove_path)
                    except Exception as e:
                        print(e)
                        flash('Could not add file')
                        return redirect(url_for('adminprofileupdate'))
            try:
                cursor=mydb.cursor(buffered=True)
                cursor.execute('update admindata set admin_username=%s,admin_address=%s,admin_phone=%s,adminimg=%s where adminid=%s',[update_username,update_address,update_phonenumber,filename,admin_data[0]])
                mydb.commit()
                cursor.close()
            except Exception as e:
                print(e)
                flash('DB error could not update data')
                return redirect(url_for('adminprofileupdate'))
            else:
                flash('Profile updated successfully')
                return redirect(url_for('adminprofileupdate'))
        return render_template('adminupdate.htm',admin_data=admin_data)
@app.route('/adminlogout')
def adminlogout():
    if session.get('admin'):
        session.pop('admin')
        flash('Logged out successfully')
        return redirect(url_for('adminlogin'))
    else:
        flash('Please login first')
        return redirect(url_for('adminlogin'))
@app.route('/usercreate',methods=['GET','POST'])
def usercreate():
    if request.method=='POST':
        username=request.form['name']
        email=request.form['email']
        password=request.form['password']
        address=request.form['address']
        usergender=request.form['usergender']
        user_phone=request.form['phone_no']
        gotp=genotp() #generates dynamic otp
        user_data={'username':username,'user_email':email,'user_password':password,'user_address':address,'user_gender':usergender,'user_phone':user_phone,'server_otp':gotp}
        subject=f"User OTP verify "
        body=f"Use the OTP :{gotp}"
        sendmail(to=email,subject=subject,body=body)
        flash('otp has been sent to given mail')
        return redirect(url_for('userotpverify',serverdata=endata(user_data)))
    return render_template('usersignup.htm')
@app.route('/userotpverify/<serverdata>',methods=['GET','POST'])
def userotpverify(serverdata):
    if request.method=='POST':
        userotp=request.form['otp']
        try:
            d_data=dndata(serverdata)
        except Exception as e:
            print(e)
            flash('Could not verify details')
            return redirect(url_for('usercreate'))
        if userotp==d_data['server_otp']:
            hash_password=bcrypt.generate_password_hash(d_data['user_password'])
            print(hash_password)
            try:
                cursor=mydb.cursor(buffered=True)
                cursor.execute('insert into userdata(userid,username,useremail,userpassword,useraddress,usergender,user_phone) values(uuid_to_bin(uuid()),%s,%s,%s,%s,%s,%s)',[d_data['username'],d_data['user_email'],hash_password,d_data['user_address'],d_data['user_gender'],d_data['user_phone']])
                mydb.commit()
                cursor.close()
            except Exception as e:
                print(e)
                flash('Could not store details')
                return redirect(url_for('userotpverify',serverdata=serverdata))
            else:
                flash('user registration successfull')
                return redirect(url_for('userlogin'))
        else:
            flash('OTP was wrong ')
            return redirect(url_for('userotpverify',serverdata=serverdata))
    return render_template('userotp.htm')
@app.route('/userlogin',methods=['GET','POST'])
def userlogin():
    if request.method=='POST':
        login_email=request.form['email']
        login_password=request.form['password']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(useremail) from userdata where useremail=%s',[login_email])
            count_email=cursor.fetchone() #none
            if count_email:
                if count_email[0]==1:
                    cursor.execute('select userpassword from userdata where useremail=%s',[login_email])
                    stored_password=cursor.fetchone()
                    if bcrypt.check_password_hash(stored_password[0],login_password):
                        print(session)
                        session['user']=login_email
                        if not session.get(login_email):
                            session[login_email]={}#cart items stored
                        return redirect(url_for('home'))
                    else:
                        flash('password was arong')
                        return redirect(url_for('userlogin'))
                elif count_email[0]==0:
                    flash('No email found')
                    return redirect(url_for('userlogin'))
            else:
                flash('Could not verify email')
                return redirect(url_for('userlogin'))
        except Exception as e:
            print(e)
            flash('could not verify userlogin')
            return redirect(url_for('userlogin'))
        
    return render_template('userlogin.htm')    
@app.route('/category/<ctype>')
def category(ctype):
    try:
        cursor=mydb.cursor(buffered=True)
        
        cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items where item_category=%s',[ctype])
        itemsdata=cursor.fetchall() 
        cursor.close()
    except Exception as e:
        print(e)
        flash('Clould not fetch items details')
        return redirect(url_for('home'))
    else:
        return render_template('dashboard.htm',itemsdata=itemsdata)
    

@app.route('/userlogout')
def userlogout():
    if session.get('user'):
        session.pop('user')
        flash('Logged out successfully')
        return redirect(url_for('home'))
    else:
        flash('Please login first')
        return redirect(url_for('home'))

@app.route('/addcart/<itemid>')
def addcart(itemid):
    if not session.get('user'):
        flash('pls login to addcart')
        return redirect(url_for('home'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items where itemid=uuid_to_bin(%s)',[itemid])
        item_data=cursor.fetchone()
        cursor.close()
    except Exception as e:
        print(e)
        flash('Could not fetch the item details')
        return redirect(url_for('home'))
    else:
        print(session,'before add-to-cart')
        if itemid not in session.get(session.get('user')):
            session[session.get('user')][itemid]=[item_data[1],1,item_data[4],item_data[5],item_data[6],item_data[7]]
            session.modified=True
            print(session,'after add-to-cart')
            flash('item added to cart')
            return redirect(url_for('home'))
        else:
            session[session.get('user')][itemid][1]+=1
            print(session,'already in cart')
            flash('item already in cart')
            return redirect(url_for('home'))

@app.route('/viewcart')
def viewcart():
    if not session.get('user'):
        flash('Please log in to view your cart.')
        return redirect(url_for('home'))
    try:
        cart=session.get(session.get('user'))
        if not cart:
            flash('Your cart is empty.')
            return redirect(url_for('home'))
        subtotal=0
        items_for_display=[]
        for i,j in cart.items():
            itemid=i
            item_name=j[0]
            item_quantity=int(j[1])
            item_price=float(j[2])
            item_category=j[4]
            item_imagename=j[5]
            subtotal = subtotal + item_price*item_quantity
            items_for_display.append([itemid, item_name, item_quantity, item_price, item_category, item_imagename, subtotal])
        delivery=40 #default delivery charge
        tax=round(subtotal*0.5, 2) #assuming tax is 5% of the subtotal
        grand_total=subtotal+delivery+tax
        return render_template('cart.htm', delivery=delivery, tax=tax, grand_total=grand_total, items_for_display=items_for_display, subtotal=subtotal)
    except Exception as e:
        print(e)
        flash('Could not fetch cart details. Please try again.')
        return redirect(url_for('home'))        

@app.route('/updatecart/<itemid>', methods=['POST'])
def updatecart(itemid):
    if not session.get('user'):
        flash('Please log in to update your cart.')
        return redirect(url_for('home'))
    try:
        updated_quantity = int(request.form.get('quantity'))
        if itemid in session.get(session.get('user')):
            session.get(session.get('user'))[itemid][1] = updated_quantity
            session.modified = True
            flash('Cart updated successfully.')
            return redirect(url_for('viewcart'))
        else:
                flash('Item not found in cart.')
                return redirect(url_for('viewcart'))
    except Exception as e:
        print('error updating cart:',str(e))
        flash('Could not update cart. Please try again.')
        return redirect(url_for('home'))

@app.route('/removecart/<itemid>')
def removecart(itemid):
    if not session.get('user'):
        flash('Please log in to remove items from your cart.')
        return redirect(url_for('home'))
    try:
        if itemid in session.get(session.get('user')):
            session.get(session.get('user')).pop(itemid)
            session.modified = True
            flash('Item removed from cart.')
            return redirect(url_for('viewcart'))
        else:
            flash('Item not found in cart.')
            return redirect(url_for('viewcart'))
    except Exception as e:
        print('error removing item from cart:',str(e))
        flash('Could not remove item from cart. Please try again.')
        return redirect(url_for('home'))
@app.route('/paycart',methods=['GET','POST'])
def paycart():
    if not session.get('user'):
        flash('pls login to buy items')
        return redirect(url_for('home'))
    try:
        #fetch all the items in cart
        cart=session.get(session.get('user'),{})
        #only usse single_buy if explicity coming from buynow route
        cart_mode=''
        if request.args.get('type')=='single':
            cart=session.get('single_buy',{})
            cart_mode='single'
        else:
            if 'single_buy' in session:
                session.pop('single_buy')
                session.modified=True
                cart_mode='cart'
        print(cart_mode,cart)
        if not cart:
            flash('No items assigned')
            return redirect(url_for('home'))
        subtotal=0
        items_data=[]
        for i,j in cart .items():
            itemid=i
            itemname=j[0]
            itemquantity=int(j[1])
            itemprice=float(j[2])
            item_category=j[4]
            itemimg=j[5]
            amount=itemquantity*itemprice
            subtotal=subtotal+itemquantity*itemprice
            items_data.append([itemid,itemname,itemquantity,itemprice,item_category,itemimg,amount])
        delivery=40
        tax=round(subtotal*0.05,2)
        grand_total=delivery+tax+subtotal
        razorpay_amount=int(grand_total*100) #convertingintp paise
        #createing Razorpay order
        order=client.order.create({
                       "amount": razorpay_amount,
                       "currency":"INR",
                       "receipt":f"{session.get('user')}",
                       "payment_capture":"1"

        })
        session['razorpay_order_id'] = order['id']
        print('order created successfully',order)
        return render_template('pay.htm',order=order,
        items_data=items_data,delivery=delivery,tax=tax,
        grand_total=grand_total,cart_mode=cart_mode)
    except Exception as e:
        print(e)
        flash('Could not create order')
        return redirect(url_for('home'))
@app.route('/success_cart', methods=['POST'])
def success_cart():
    try:
        payment_id = request.form['razorpay_payment_id']
        order_id = request.form['razorpay_order_id']
        signature = request.form['razorpay_signature']
        amount = float(request.form['grand_total'])
        mode = request.form['mode']  # single or cart

        # Verify Razorpay signature
        param_dict = {
            "razorpay_order_id": order_id,
            "razorpay_payment_id": payment_id,
            "razorpay_signature": signature
        }

        try:
            client.utility.verify_payment_signature(param_dict)
        except Exception as e:
            print("Verification Error:", str(e))
            flash('Verification failed')
            return redirect(url_for('home'))

        # Get cart data
        if mode == 'single':
            cart = session.get('single_buy', {})
        else:
            if 'single_buy' in session:
                session.pop('single_buy')
                session.modified = True

            cart = session.get(session.get('user'), {})

        if not cart:
            flash('No details in cart')
            return redirect(url_for('home'))

        # Calculate totals
        items_total = sum(float(v[2]) * int(v[1]) for v in cart.values())
        delivery = 40
        tax = round(items_total * 0.05, 2)
        grand_total = items_total + delivery + tax

        print("Paid Amount:", amount)
        print("Calculated Amount:", grand_total)

        if round(amount, 2) != round(grand_total, 2):
            flash('Amount invalid')
            return redirect(url_for('viewcart'))

        try:
            cursor = mydb.cursor(buffered=True)

            # Get user id
            cursor.execute(
                'SELECT userid FROM userdata WHERE useremail=%s',
                [session.get('user')]
            )
            user = cursor.fetchone()

            if not user:
                flash('User not found')
                return redirect(url_for('home'))

            userid = user[0]

            # Insert order
            cursor.execute(
                '''
                INSERT INTO orders
                (razorpay_orderid, razorpay_paymentid, userid,
                 total_amount, delivery, tax, grand_total)
                VALUES (%s,%s,%s,%s,%s,%s,%s)
                ''',
                [
                    order_id,
                    payment_id,
                    userid,
                    items_total,
                    delivery,
                    tax,
                    grand_total
                ]
            )

            order_table_id = cursor.lastrowid

            # Insert order items
            insert_itemdetails = '''
            INSERT INTO order_items_details
            (ordid,itemid,item_name,item_price,item_quantity,
             subtotal,item_category,item_imgname)
            VALUES
            (%s,UUID_TO_BIN(%s),%s,%s,%s,%s,%s,%s)
            '''

            for itemid, item in cart.items():

                itemname = item[0]
                itemquantity = int(item[1])
                itemprice = float(item[2])
                item_category = item[4]
                item_imgname = item[5]

                subtotal = itemquantity * itemprice

                cursor.execute(
                    insert_itemdetails,
                    [
                        order_table_id,
                        itemid,
                        itemname,
                        itemprice,
                        itemquantity,
                        subtotal,
                        item_category,
                        item_imgname
                    ]
                )

            mydb.commit()
            cursor.close()

        except Exception as e:
            mydb.rollback()
            print("MySQL Error:", str(e))
            flash('Could not store order details')
            return redirect(url_for('home'))

        # Clear session data
        if mode == 'single':
            session.pop('single_buy', None)
        else:
            session[session.get('user')] = {}

        session.modified = True

        flash('Order details successfully stored')
        return redirect(url_for('home'))

    except Exception as e:
        print('Payment Failed:', str(e))
        flash('Payment verification failed')
        return redirect(url_for('home'))
@app.route('/myorders')
def myorders():
    if not session.get('user'):
        flash('pls login to view orders')
        return redirect(url_for('home'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid from userdata where useremail=%s',[session.get('user')])
        user=cursor.fetchone()[0]
        if user:
            cursor.execute('select * from orders where userid=%s order by orderid desc',[user])
            order_list=cursor.fetchall()
            cursor.close()
            return render_template('myorders.htm',order_data=order_list)
        else:
            flash('could not verify user')
            return redirect(url_for('home'))
    except Exception as e:
        print(e)
        flash('could get the list of orders')
        return redirect(url_for('home'))

@app.route('/myorder_details/<ordid>')
def myorder_details(ordid):
    if not session.get('user'):
        flash('pls login to view orders')
        return redirect(url_for('userlogin'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid from userdata where useremail=%s',[session.get('user')])
        user=cursor.fetchone()[0]
        if user:
            cursor.execute('select * from orders where userid=%s and orderid=%s ' ,[user, ordid])
            order_data=cursor.fetchone()
            cursor.execute('select order_detailsid,ordid,bin_to_uuid(itemid),item_name,item_price,item_quantity,subtotal,item_category,item_imgname from order_items_details where ordid=%s',[ordid])
            ordered_items_list=cursor.fetchall()
            cursor.close()
            return render_template('order_details.htm',order_data=order_data)
        else:
            flash('could not verify user')
            return redirect(url_for('home'))
    except Exception as e:
        print(e)
        flash('could not get the list of orders')
        return redirect(url_for('home'))
@app.route('/getinvoice/<int:ordid>')
def getinvoice(ordid):
    if not session.get('user'):
        flash('pls login to view orders')
        return redirect(url_for('userlogin'))
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select userid from userdata where useremail=%s',[session.get('user')])
        user=cursor.fetchone()[0]
        if user:
            cursor.execute('select * from orders where userid=%s and orderid=%s',[user, ordid]
)
            order_data=cursor.fetchone()
            cursor.execute('select order_detailsid,ordid,itemid,item_name,item_price,item_quantity,subtotal,item_category,item_imgname from order_items_details where ordid=%s',[ordid])
            ordered_items_list=cursor.fetchall()
            cursor.close()
            html=render_template('invoice.htm',order_data=order_data,ordered_items_list=ordered_items_list)
            #generating pdf using pdfkit
            config=pdfkit.configuration(wkhtmltopdf=r'C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe')
            pdf=pdfkit.from_string(html,False,configuration=config)
            response=make_response(pdf)
            response.headers['Content-Type']='application/pdf'
            response.headers['Content-Disposition']=(f'attachment; filename=invoice_{ordid}.pdf')
            return response
        else:
            flash('could not verify user')
            return redirect(url_for('home'))
    except Exception as e:
        print(e)
        flash('could not get the list of orders')
        return redirect(url_for('home'))

@app.route('/buy_now',methods=['POST'])
def buy_now():
    if not session.get('user'):
        flash('please login to but items')
        return redirect(url_for('userlogin'))
    itemid=request.form['itemid']
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('''select bin_to_uuid(itemid),item_name,item_description,
        item_about,item_price,item_quantity,item_category,item_filename 
        from items where itemid=uuid_to_bin(%s)''',[itemid])
        item_data=cursor.fetchone()
        cursor.close()
    except Exception as e:
        print(e)
        flash('Could not fetch the item details')
        return redirect(url_for('home'))
    else:
        session['single_buy']={itemid:[item_data[1],1,item_data[4],item_data[5],item_data[6],item_data[7]]}
        session.modified=True
        print(session,'after single buy item added')
        return redirect(url_for('paycart',
        type='single'))

@app.route('/usersearch',methods=['POST'])
def usersearch():
    searchdata=request.form['q']
    strg=['A-Za-z0-9']
    pattern=re.compile(f'^{strg}',re.IGNORECASE)
    if pattern.match(searchdata):
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items where item_name like %s or item_description like %s or item_about like %s or item_price like %s or item_quantity like %s or item_category like %s',[searchdata+'%',searchdata+'%',searchdata+'%',searchdata+'%',searchdata+'%',searchdata+'%'])
            itemsdata=cursor.fetchall()
            cursor.close()
        except Exception as e:
            print(e)
            flash('Could not fetch the item details')
            return redirect(url_for('home'))
        else:
            return render_template('dashboard.htm',itemsdata=itemsdata)
    else:
        flash('Invalid search data')
        return redirect(url_for('home'))
@app.route('/descitem/<itemid>')
def descitem(itemid):
    try:
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select bin_to_uuid(itemid),item_name,item_description,item_about,item_price,item_quantity,item_category,item_filename from items where itemid=uuid_to_bin(%s)',[itemid])
        item_data=cursor.fetchone() 
        cursor.close()
    
    except Exception as e:
        print(e)
        flash('Clould not fetch items details')
        return redirect(url_for('home'))
    else:
        return render_template('desc.htm',item_data=item_data)

@app.route('/addreview/<itemid>', methods=['GET', 'POST'])
def addreview(itemid):

    if not session.get('user'):
        flash('Please login first')
        return redirect(url_for('userlogin'))

    if request.method == 'POST':

        review_text = request.form['review_text']
        review_rating = request.form['rating']

        try:
            cursor = mydb.cursor(buffered=True)

            cursor.execute(
                'select userid from userdata where useremail=%s',
                [session.get('user')]
            )

            user = cursor.fetchone()

            if user:

                cursor.execute(
                    '''
                    insert into item_reviews
                    (review_text, rating, itemid, userid)
                    values (%s, %s, uuid_to_bin(%s), %s)
                    ''',
                    [review_text, review_rating, itemid, user[0]]
                )

                mydb.commit()
                cursor.close()

            else:
                flash('User not found')
                return redirect(url_for('descitem', itemid=itemid))

        except Exception as e:
            print(e)
            flash('Could not save review')
            return redirect(url_for('descitem', itemid=itemid))

        flash('Review added successfully')
        return redirect(url_for('descitem', itemid=itemid))
    return render_template('addreview.htm', itemid=itemid)

@app.route('/readreview/<itemid>')
def readreview(itemid):

    try:
        cursor = mydb.cursor(buffered=True)

        # Fetch item details
        cursor.execute("""
            SELECT
                bin_to_uuid(itemid),
                item_name,
                item_description,
                item_about,
                item_price,
                item_quantity,
                item_category,
                item_filename
            FROM items
            WHERE itemid = uuid_to_bin(%s)
        """, [itemid])

        item_data = cursor.fetchone()

        # Fetch reviews
        cursor.execute("""
            SELECT
                ir.review_text,
                ir.rating,
                u.username
            FROM item_reviews ir
            JOIN userdata u
            ON ir.userid = u.userid
            WHERE ir.itemid = uuid_to_bin(%s)
            ORDER BY ir.reviewid DESC
        """, [itemid])

        reviews = cursor.fetchall()

        cursor.close()

    except Exception as e:
        print(e)
        flash("Could not fetch reviews")
        return redirect(url_for('descitem', itemid=itemid))

    return render_template(
        "read_review.htm",
        reviews=reviews,
        item_data=item_data,
        itemid=itemid
    )
@app.route('/userforgotpassword',methods=['GET','POST'])
def userforgotpassword():
    if request.method=='POST':
        forgot_email=request.form['email']
        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select count(*) from userdata where useremail=%s',[forgot_email])
            count_email=cursor.fetchone()[0]
            if count_email==1:
                subject=f"User Reset-link for forgot password"
                body=f"Reset-link for user forgot password: {url_for('usernewpassword',data=endata(forgot_email),_external=True)}"
                sendmail(to=forgot_email,subject=subject,body=body)
                flash('Resetlink has sent to Given mail')
                return redirect(url_for('userforgotpassword'))
            elif count_email==0:
                flash('No Email found pls check')
                return redirect(url_for('userforgotpassword'))
        except Exception as e:
            print(e)
            flash('Could not sent resetlink')
            return redirect(url_for('userforgotpassword'))
    return render_template('userforgot.htm')


@app.route('/usernewpassword/<data>',methods=['GET','PUT'])
def usernewpassword(data):
    if request.method=='PUT':
        try:
            forgot_email=dndata(data)
            print(forgot_email)
        except Exception as e:
            print(e)
            flash('Could not verify the email')
            return redirect(url_for('usernewpassword',data=data))

        print(request.get_json())
        npassword=request.get_json()['new_password']
        hash_password=bcrypt.generate_password_hash(npassword)

        try:
            cursor=mydb.cursor(buffered=True)
            cursor.execute(
                'update userdata set userpassword=%s where useremail=%s',
                [hash_password,forgot_email]
            )
            mydb.commit()
            cursor.close()
        except Exception as e:
            print(e)
            flash('could not update password')
            return redirect(url_for('usernewpassword',data=data))
        else:
            flash('password updated successfully')
            return jsonify({"message":"password updated successfully"})

    return render_template('usernewpassword.htm',data=data)

@app.route('/adminnewpassword/<data>', methods=['GET', 'PUT'])
def adminnewpassword(data):
    if request.method == 'PUT':
        try:
            forgot_email = dndata(data)

            request_data = request.get_json()
            npassword = request_data['new_password']

            hash_password = bcrypt.generate_password_hash(npassword).decode('utf-8')

            cursor = mydb.cursor(buffered=True)

            # ✅ FIXED QUERY (THIS IS THE IMPORTANT PART)
            cursor.execute(
                '''UPDATE admindata 
                   SET admin_password = %s 
                   WHERE admin_useremail = %s''',
                (hash_password, forgot_email)
            )

            mydb.commit()
            cursor.close()

            return jsonify({"message": "Password updated successfully"}), 200

        except Exception as e:
            print(e)
            return jsonify({"error": "Could not update password"}), 400

    return render_template('newpassword.htm', data=data)
@app.route('/adminforgotpassword', methods=['GET', 'POST'])
def adminforgotpassword():
    if request.method == 'POST':
        forgot_email = request.form.get('forgot_email')
        try:
            cursor = mydb.cursor(buffered=True)
            cursor.execute('select count(*) from admindata where admin_useremail=%s',[forgot_email])
            count_email = cursor.fetchone()[0]
            if count_email == 1:
                subject = "Admin Reset Link For Forgot Password"
                body = f"""
                Click the link below to reset your password:
                {url_for('adminnewpassword',data=endata(forgot_email),_external=True)}"""
                sendmail(to=forgot_email,subject=subject,body=body)
                flash('Reset link has been sent to your email')
                return redirect(url_for('adminforgotpassword'))
            else:
                flash('No email found. Please check again.')
                return redirect(url_for('adminforgotpassword'))
        except Exception as e:
            print(e)
            flash('Could not send reset link')
            return redirect(url_for('adminforgotpassword'))
    return render_template('adminforgotpwd.htm')
@app.route('/adminsearch', methods=['POST'])
def adminsearch():
    if not session.get('admin'):
        flash('Please login to access admin dashboard')
        return redirect(url_for('adminlogin'))

    searchdata = request.form['q']

    try:
        cursor = mydb.cursor(buffered=True)

        # Get current admin id
        cursor.execute(
            'select adminid from admindata where admin_useremail=%s',
            [session.get('admin')]
        )
        admin = cursor.fetchone()

        if not admin:
            flash('Admin not found')
            return redirect(url_for('admindashboard'))

        cursor.execute(
            '''
            select
                bin_to_uuid(itemid),
                item_name,
                item_description,
                item_about,
                item_price,
                item_quantity,
                item_category,
                item_filename
            from items
            where added_by=%s
            and (
                item_name like %s
                or item_description like %s
                or item_about like %s
                or item_category like %s
            )
            ''',
            [
                admin[0],
                '%' + searchdata + '%',
                '%' + searchdata + '%',
                '%' + searchdata + '%',
                '%' + searchdata + '%'
            ]
        )

        allitemsdata = cursor.fetchall()
        cursor.close()

        return render_template(
            'viewall_items.htm',
            allitemsdata=allitemsdata
        )

    except Exception as e:
        print(e)
        flash('Could not search items')
        return redirect(url_for('viewallitems'))

app.run(debug=True,use_reloader=True)