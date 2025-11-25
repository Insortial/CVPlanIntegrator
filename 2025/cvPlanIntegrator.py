import os
import pyodbc
import sys
import pandas as pd
import configparser
import sqlalchemy as sa
from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import URL
from sqlalchemy import create_engine, text
from sqlmodels import JobInfo, Plan, PlanBuilder, PlanEO, PlanProject, Rooms, Cabinets
from PyQt6.QtWidgets import QApplication, QMainWindow
from PyQt6.QtCore import QTimer
from CVPlanUploader import Ui_MainWindow

class MyWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        
        #Setting up Table Variables
        self.job_info = None
        self.room_info = None
        self.cabinet_info = None
        self.molding = None
        self.tops = None
        self.doors = None
        self.drawers = None
        self.rollouts = None
        self.sections = None
        self.scabinets = None
        self.parts = None
        self.cv_materials = None

        #Setting up dropdown values
        self.customer_drop_downs = []
        self.project_drop_downs = []
        self.plan_drop_downs = []
        self.eo_drop_downs = []

        #Adding default values to dropdowns
        self.ui.builderDropdown.addItem("None")
        self.ui.projectDropdown.addItem("None")
        self.ui.planDropdown.addItem("None")
        self.ui.eoDropdown.addItem("None")
        self.ui.newEODropdown.addItems([str(num) for num in range(1,11)])

        #Setting up Job Variables
        self.job_id = ''
        self.job_name = ''
        self.cvj_exists = False
        self.drop_down_values = []
        
        self.newPlan = False
        self.newEO = False
        self.newProject = False
        self.newBuilder = False

        self.isProd = True

        #Hide status label
        self.ui.statusLabel.hide()

        #Connecting function to buttons
        self.ui.addPlan.clicked.connect(self.planButton)
        self.ui.addEO.clicked.connect(self.EOButton)
        self.ui.addProject.clicked.connect(self.projectButton)
        self.ui.addBuilder.clicked.connect(self.builderButton)
        self.ui.submitCVJ.clicked.connect(self.pushTables)
        
        #Connecting method to combobox
        self.ui.builderDropdown.activated.connect(self.selectBuilder)
        self.ui.projectDropdown.activated.connect(self.selectProject)
        self.ui.eoDropdown.activated.connect(self.selectEO)

        #Connecting method to checkbox
        self.ui.prodCheckBox.clicked.connect(self.prodSelect)
        self.ui.planCheckBox.clicked.connect(self.planSelect)

        #Disabling EO button and dropdown by default
        self.ui.addEO.setEnabled(False)
        self.ui.eoDropdown.setEnabled(False)

        #Hide New Inputs
        self.ui.planInput.hide()
        self.ui.projectInput.hide()
        self.ui.builderInput.hide()
        self.ui.newEODropdown.hide()

        self.retrieveTables()
        self.retrieveBuilders()

    def prodSelect(self):
        self.isProd = True
        self.ui.prodCheckBox.setChecked(True)
        self.retrieveBuilders()
        self.ui.addEO.setEnabled(False)
        self.ui.eoDropdown.setEnabled(False)
        self.resetDropDowns()

        if self.ui.planCheckBox.isChecked():
            self.ui.planCheckBox.setChecked(False)

    def planSelect(self):
        self.isProd = False
        self.ui.planCheckBox.setChecked(True)
        self.retrieveBuilders()
        self.ui.addEO.setEnabled(True)
        self.ui.eoDropdown.setEnabled(True)
        self.resetDropDowns()

        if self.ui.prodCheckBox.isChecked():
            self.ui.prodCheckBox.setChecked(False)

    def fetchDropDowns(self, query, params=[]):
        dropDownValues = None
        try:
            connection = pyodbc.connect(server_string)
            cursor = connection.cursor()

            if(cursor):
                if(len(params) > 0):
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)

                dropDownValues = cursor.fetchall()
        except pyodbc.Error as e:
            print(f"Error: {e}")

        finally:
            if 'cursor' in locals():
                cursor.close()
            if 'connection' in locals():
                connection.close()
        
        return dropDownValues

    def retrieveBuilders(self):
        self.ui.builderDropdown.clear()
        try:
            query = """SELECT [Customer ID] AS planBuilderID, [Customer Name] AS builderName, 'p&d' AS type
                        FROM [EXCELP&D].dbo.[Customers]
                        UNION
                        SELECT planBuilderID, builderName  + ' (plan)' AS builderName, 'plan' AS type
                        FROM [PlanBuilder]
                        WHERE isDeleted = 0"""
            customers = self.fetchDropDowns(query)
        except pyodbc.Error as e:
            print(f"Error: {e}")

        self.ui.builderDropdown.addItem("None")
        if len(customers) > 0:
            if self.isProd:
                customers = [item for item in customers if item[2] == 'p&d']
            else:
                customers = [item for item in customers if item[2] == 'plan']

            self.customer_drop_downs = customers
            self.ui.builderDropdown.addItems([item[1] for item in customers])

    def selectBuilder(self, index):
        try:
            if index == 0:
                return
            
            selected = self.customer_drop_downs[index - 1]
            selectedType = selected[2]

            if(selectedType == 'p&d'):
                query = """SELECT [Project ID] AS planProjectID, [Project Name] AS projectName, [Customer IDFK] AS planBuilderIDFK , 'p&d' AS type
                        FROM [EXCELP&D].[dbo].[Projects]
                        WHERE [Customer IDFK] = ?"""
            elif(selectedType == 'plan'):
                query = """SELECT planProjectID, projectName + ' (plan)' AS projectName, planBuilderIDFK, 'plan' AS type
                       FROM [PlanProject]
                       WHERE planBuilderIDFK = ? AND isDeleted = 0"""
            
            builderID = selected[0]
            projects = self.fetchDropDowns(query, [builderID])

        except pyodbc.Error as e:
            print(f"Error: {e}")

        self.ui.projectDropdown.clear()
        self.ui.projectDropdown.addItem("None")
        self.ui.planDropdown.clear()
        self.ui.planDropdown.addItem("None")
        self.ui.eoDropdown.clear()
        self.ui.eoDropdown.addItem("None")
        self.ui.newEODropdown.clear()

        self.ui.newEODropdown.addItems([str(num) for num in range(1,11)])

        if len(projects) > 0:
            self.project_drop_downs = projects
            self.ui.projectDropdown.addItems([item[1] for item in projects])

    def selectProject(self, index):
        try:
            if(index == 0):
                self.ui.newEODropdown.addItems([str(num) for num in range(1,11)])
                self.eo_drop_downs = []
                return
            
            selected = self.project_drop_downs[index - 1]
            selectedType = selected[3]

            if(selectedType == 'p&d'):
                query = """SELECT jobInfoIDFK, planNumber, planID, projectIDFK
                        FROM [EXCELP&D].[dbo].[Plan]
                        WHERE projectIDFK = ?"""
            elif(selectedType == 'plan'):
                query = """ SELECT eoID, eoPhase, planProjectIDFK
                        FROM [PlanEO]
                        WHERE planProjectIDFK = ? AND isDeleted = 0"""
                
            projectID = selected[0]
            eos = self.fetchDropDowns(query, [projectID])
        except pyodbc.Error as e:
            print(f"Error: {e}")

        self.ui.planDropdown.clear()
        self.ui.planDropdown.addItem("None")
        self.ui.eoDropdown.clear()
        self.ui.eoDropdown.addItem("None")
        self.ui.newEODropdown.clear()

        self.eo_drop_downs = eos
        if len(eos) > 0:
            if self.isProd:
                plans = eos
                self.plan_drop_downs = plans
                self.ui.planDropdown.addItems([item[1] for item in plans])
            else:
                eoNumbers = [str(item[1]) for item in eos]
                self.ui.eoDropdown.addItems(eoNumbers)

                if(not self.newProject):
                    self.ui.newEODropdown.clear()
                    for num in range(1, 11):
                        if str(num) not in [str(item[1]) for item in self.eo_drop_downs]:
                            self.ui.newEODropdown.addItem(str(num))
        else:
            self.ui.newEODropdown.clear()
            self.ui.newEODropdown.addItems([str(num) for num in range(1,11)])

    def selectEO(self, index):
        try:
            if index == 0:
                return
            
            query = """SELECT jobInfoID, planNumber, [Job Name]
                       FROM [CV_JobInfo]
                       WHERE eoIDFK = ? AND isDeleted = 0"""
            plans = self.fetchDropDowns(query, [self.eo_drop_downs[index - 1][0]])

        except pyodbc.Error as e:
            print(f"Error: {e}")

        self.ui.planDropdown.clear()
        self.ui.planDropdown.addItem("None")

        if(index == 0):
            return

        if len(plans) > 0:
            self.plan_drop_downs = plans
            self.ui.planDropdown.addItems([item[1] for item in plans])

    def dropDownSelect(self, index):
        self.cvj_exists = self.drop_down_values[index][2] is not None
        self.updateCVJStatus(self.cvj_exists)

    def updateCVJStatus(self, cvj_exists):
        if cvj_exists:
            text = "CVJ Exists"
            color = '#d9a03e'
        else:
            text = "No CVJ"
            color = '#57d911'
        
        self.ui.cvjStatusLabel.setText(text)
        self.ui.cvjStatusLabel.setStyleSheet(f"color: {color}")

    def builderButton(self):
        if(not self.newBuilder):
            self.switchBuilderWidget(True)
            self.switchProjectWidget(True)
            self.switchPlanWidget(True)
            self.switchEOWidget(True)

            self.ui.addEO.hide()
            self.ui.addProject.hide()
            self.ui.addPlan.hide()
        else:
            self.switchBuilderWidget(False)
            self.switchProjectWidget(False)
            self.switchPlanWidget(False)
            self.switchEOWidget(False)

            self.ui.addEO.show()
            self.ui.addProject.show()
            self.ui.addPlan.show()

    def projectButton(self):
        if(not self.newProject):
            self.switchProjectWidget(True)
            self.switchPlanWidget(True)
            self.switchEOWidget(True)

            self.ui.addEO.hide()
            self.ui.addPlan.hide()
        else:
            self.switchProjectWidget(False)
            self.switchPlanWidget(False)
            self.switchEOWidget(False)

            self.ui.addEO.show()
            self.ui.addPlan.show()

    def EOButton(self):
        if(not self.newEO):
            self.switchEOWidget(True)
            self.switchPlanWidget(True)

            self.ui.addPlan.hide()
        else:
            self.switchEOWidget(False)
            self.switchPlanWidget(False)

            self.ui.addPlan.show()

    def planButton (self):
        if(not self.newPlan):
            self.switchPlanWidget(True)
        else:
            self.switchPlanWidget(False)
    
    def switchBuilderWidget(self, newBuilder):
        self.ui.addBuilder.show()

        if(newBuilder):
            self.ui.builderDropdown.hide()
            self.ui.builderInput.show()
            self.ui.addBuilder.setText("Select Builder")
        else:
            self.ui.builderDropdown.show()
            self.ui.builderInput.hide()
            self.ui.addBuilder.setText("Add Builder")

        self.ui.builderInput.setText("")
        self.newBuilder = newBuilder

    def switchProjectWidget(self, newProject):
        self.ui.addProject.show()

        if(newProject):
            self.ui.projectDropdown.hide()
            self.ui.projectInput.show()
            self.ui.addProject.setText("Select Project")

            self.ui.newEODropdown.clear()
        else:
            self.ui.eoDropdown.clear()
            self.ui.eoDropdown.addItem("None")
            
            self.ui.projectDropdown.setCurrentIndex(0)
            self.ui.projectDropdown.show()
            self.ui.projectInput.hide()
            self.ui.addProject.setText("Add Project")

        self.ui.projectInput.setText("")
        self.newProject = newProject

    def switchEOWidget(self, newEO):
        self.ui.addEO.show()

        if(newEO):
            self.ui.eoDropdown.hide()
            self.ui.newEODropdown.show()
            self.ui.addEO.setText("Select EO")

            if(self.newProject):
                self.ui.newEODropdown.addItems([str(num) for num in range(1,11)])
        else:
            self.ui.eoDropdown.show()
            self.ui.newEODropdown.hide()
            self.ui.addEO.setText("Add EO")

        self.ui.projectInput.setText("")
        self.newEO = newEO

    def switchPlanWidget(self, newPlan):
        self.ui.addPlan.show()

        if(newPlan):
            self.ui.planDropdown.hide()
            self.ui.planInput.show()
            self.ui.addPlan.setText("Select Plan")
        else:
            self.ui.planDropdown.show()
            self.ui.planInput.hide()
            self.ui.addPlan.setText("Add Plan")
        
        self.ui.planInput.setText("")
        self.newPlan = newPlan

    def retrieveTables(self):
        try:
            with report_engine.begin() as conn:
                #Write code to recognize which version of CV we are using
                #If it is not CV2021 there should be a CxMaterials table that contains table names
                #If it is then we need to open a separate connection to the PSNC-CV.mdb file and open the Materials table there

                df = pd.read_sql_query(sa.text("SELECT * FROM [Job Info]"), conn)

                self.job_name = df['Job Name'][0]
                self.job_number = df['Job Number'][0]

                selected_columns = ["Job Number", "Job Name", "Key Name", "Customer ID", "Customer Name", "Customer Address"]
                df = df[selected_columns]
                df.rename(columns={
                    "Job Number": "Job_Number",
                    "Job Name": "Job_Name",
                    "Key Name": "Key_Name",
                    "Customer ID": "Customer_ID",
                    "Customer Name": "Customer_Name",
                    "Customer Address": "Customer_Address"
                }, inplace=True)
                self.job_info = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Rooms]"), conn)
                df = df.drop(columns=['Job ID', 'RoomID'])
                self.room_info = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Cabinets]"), conn)
                df.rename(columns={
                    'Cabinet ID': 'cabinetNumber',
                    "Wall ID": "Wall_ID",
                    "Width String": "Width_String",
                    "Height String": "Height_String",
                    "Depth String": "Depth_String",
                    "Cabinet Name": "Cabinet_Name",
                    "Cabinet Type": "Cabinet_Type",
                    "Cabinet Style": "Cabinet_Style",
                    "Left Scribe": "Left_Scribe",
                    "Left Scribe String": "Left_Scribe_String",
                    "Right Scribe": "Right_Scribe",
                    "Right Scribe String": "Right_Scribe_String",
                    "Left End": "Left_End",
                    "Right End": "Right_End",
                    "Toe Height": "Toe_Height",
                    "Toe Height String": "Toe_Height_String",
                    "Toe Recess": "Toe_Recess",
                    "Toe Recess String": "Toe_Recess_String",
                    "Soffit Height": "Soffit_Height",
                    "Soffit Height String": "Soffit_Height_String",
                    "Elevation String": "Elevation_String",
                    "Finished Area": "Finished_Area",
                    "Assembly Labor": "Assembly_Labor",
                    "Additional Labor": "Additional_Labor",
                    "Cabinet Face": "Cabinet_Face"
                }, inplace=True)
                self.cabinet_info = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Molding]"), conn)
                self.molding = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Tops]"), conn)
                self.tops = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Doors]"), conn)
                self.doors = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Drawers]"), conn)
                self.drawers = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Rollouts]"), conn)
                df = df.drop(columns=['Image'])
                self.rollouts = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Sections]"), conn)
                self.sections = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Stock Cabinets]"), conn)
                self.scabinets = df

                df = pd.read_sql_query(sa.text("SELECT * FROM [Parts]"), conn)
                self.parts = df

                """ df = pd.read_sql_query(sa.text("SELECT C.Name, P.* FROM [Parts] AS P INNER JOIN [CxMaterial] AS C ON P.[Material ID] = C.ID"), conn)
                parts_df = df """

                self.ui.jobDescription.setText(f"Description: {self.job_name}")
                self.ui.jobNumber.setText(f"Number: {self.job_number}")
        except Exception as e:
            print(f"Error occurred when retrieving tables: {e}")

    def setStatusLabel(self, isSuccess):
        self.ui.statusLabel.show()
        if isSuccess:
            text = "Successfully Submitted"
            color = '#57d911'
        else:
            text = "Failed to Submit"
            color = '#d9a03e'
        
        self.ui.statusLabel.setText(text)
        self.ui.statusLabel.setStyleSheet(f"color: {color}")

        QTimer.singleShot(5000, lambda: self.ui.statusLabel.hide())

    def pushTables(self):
        try:
            print(f"New Builder: {self.newBuilder}")
            print(f"New Project: {self.newProject}")
            print(f"New E0: {self.newEO}")
            print(f"New Plan: {self.newPlan}")
            builderIndex = self.ui.builderDropdown.currentIndex() - 1
            projectIndex = self.ui.projectDropdown.currentIndex() - 1
            eoIndex = self.ui.eoDropdown.currentIndex() - 1
            planIndex = self.ui.planDropdown.currentIndex() - 1
            isPlan = False
            
            plan_builder_id = None
            with server_engine.begin() as conn:
                roomID_dict = {}
                cabinetID_dict = {}

                if(self.newBuilder):
                    plan_builder_session = server_session.merge(PlanBuilder(builderName=self.ui.builderInput.text()))
                    server_session.flush()
                    plan_builder_id = plan_builder_session.planBuilderID
                else:
                    selected_builder = self.customer_drop_downs[builderIndex]
                    plan_builder_id = selected_builder[0]


                if(self.newProject):
                    #Adding PlanProject row
                    plan_project_session = server_session.merge(PlanProject(planBuilderIDFK=plan_builder_id, projectName=self.ui.projectInput.text()))
                    server_session.flush()
                    plan_project_id = plan_project_session.planProjectID
                else:
                    selected_project = self.project_drop_downs[projectIndex]
                    isPlan = selected_project[3] == 'p&d'
                    plan_project_id = selected_project[0]

                if(self.newEO):
                    eo_session = server_session.merge(PlanEO(planProjectIDFK=plan_project_id if not isPlan else None, projectIDFK=plan_project_id if isPlan else None, eoPhase=self.ui.newEODropdown.currentText()))
                    server_session.flush()
                    eo_id = eo_session.eoID

                    self.job_info.insert(1, "eoIDFK", [eo_id], True)
                else:
                    selected_eo = self.eo_drop_downs[eoIndex]
                    self.job_info.insert(1, "eoIDFK", [None if self.isProd else selected_eo[0]], True)

                if(self.newPlan):
                    self.job_info.insert(1, "planNumber", [self.ui.planInput.text()], True)
                else:
                    retrieved_job_info = self.plan_drop_downs[planIndex]
                    selected_plan = self.plan_drop_downs[planIndex]
                    
                    self.job_info.insert(1, "planNumber", [selected_plan[1]], True)
                    with server_engine.begin() as conn:
                        #Delete JobInfo and all associated rows for non bid
                        #conn.execute(sa.text(f"EXEC delete_CVJ @lotID = {lotID};"))

                        #Delete Bid and all associated rows
                        if retrieved_job_info[0] is not None:
                            conn.execute(sa.text(f"EXEC delete_CVJBid @jobInfoID = {retrieved_job_info[0]};"))
                        conn.commit()

                #Adding JobInfo to Table
                #When adding new plan
                self.job_info = self.job_info[['Job_Name', 'Job_Number', 'Key_Name', 'planNumber', 'eoIDFK']]
                for _, row in self.job_info.iterrows():
                    job_info_session = server_session.merge(JobInfo(**row.to_dict()))
                    server_session.flush()
                    job_info_id = job_info_session.jobInfoID

                server_session.commit()
                print("Finished Adding JobInfo")   

                #Updating Plan row with new jobInfoIDFK
                if self.isProd:
                    with server_engine.begin() as conn:
                        selected_plan = self.plan_drop_downs[planIndex]
                        print(selected_plan)
                        conn.execute(sa.text(f"UPDATE [EXCELP&D].[dbo].[Plan] SET jobInfoIDFK = {job_info_id} WHERE planID = {selected_plan[2]};"))
                        conn.commit()
                print("Finished Updating Plan jobInfoIDFK")

                #Adding Rooms to Table
                self.room_info["jobInfoIDFK"] = job_info_id

                for _, row in self.room_info.iterrows():
                    instance = server_session.merge(Rooms(**row.to_dict()))
                    server_session.flush()
                    roomID_dict[instance.RoomNumber] = instance.RoomID
                    
                server_session.commit()
                print("Finished Adding Rooms")   

                #Adding Cabinets to Table
                self.cabinet_info["roomIDFK"] = self.cabinet_info["Room ID"].map(roomID_dict)
                self.cabinet_info = self.cabinet_info.drop(columns=['Room ID', 'Image', 'LeftEndType', 'RightEndType'])

                for _, row in self.cabinet_info.iterrows():
                    instance = server_session.merge(Cabinets(**row.to_dict())) 
                    server_session.flush()
                    cabinetID_dict[instance.cabinetNumber] = instance.Cabinet_ID
                cabinetID_dict[0] = 0
                server_session.commit()
                print("Finished Adding Cabinets")    

                #Adding Molding to Table
                self.molding["roomIDFK"] = self.molding["Room ID"].map(roomID_dict)
                self.molding = self.molding.drop(columns='Room ID')
                self.molding.to_sql("CV_Molding", server_engine, if_exists="append", index=False)
                print("Finished Adding Molding")

                #Adding Tops to Table
                self.tops["roomIDFK"] = self.tops["Room ID"].map(roomID_dict)
                self.tops = self.tops.drop(columns='Room ID')
                self.tops.to_sql("CV_Tops", server_engine, if_exists="append", index=False)
                print("Finished Adding Tops")

                #Adding Doors to Table
                self.doors["cabinetIDFK"] = self.doors["Cabinet ID"].map(cabinetID_dict)
                self.doors = self.doors.drop(columns=['Cabinet ID', 'Image'])
                self.doors.to_sql("CV_Doors", server_engine, if_exists="append", index=False)
                print("Finished Adding Doors")

                #Adding Drawers to Table
                self.drawers["cabinetIDFK"] = self.drawers["Cabinet ID"].map(cabinetID_dict)
                self.drawers = self.drawers.drop(columns='Cabinet ID')
                self.drawers.to_sql("CV_Drawers", server_engine, if_exists="append", index=False)
                print("Finished Adding Drawers")

                #Adding Rollouts to Table
                self.rollouts["cabinetIDFK"] = self.rollouts["Cabinet ID"].map(cabinetID_dict)
                self.rollouts = self.rollouts.drop(columns='Cabinet ID')
                self.rollouts.to_sql("CV_Rollouts", server_engine, if_exists="append", index=False)
                print("Finished Adding Rollouts")

                """ #Adding Sections to Table (NOT USABLE)
                sections.insert(0, "cabinetIDFK", cabinet_id, True)
                drawers = drawers.drop(columns='Cabinet ID')
                sections.to_sql("CV_Sections", server_engine, if_exists="append", index=False)
                print("Finished Adding Sections")"""

                #Adding Stock Cabinets to Table
                self.scabinets["cabinetIDFK"] = self.scabinets["SCabinet ID"].map(cabinetID_dict)
                self.scabinets = self.scabinets.drop(columns='SCabinet ID')
                self.scabinets.to_sql("CV_StockCabinets", server_engine, if_exists="append", index=False)
                print("Finished Adding Stock Cabinets")

                #Adding Parts to Table 
                self.parts = self.parts.drop(columns=['ID'])
                self.parts["Quantity"] = self.parts.groupby(['Cabinet ID', 'Part ID', 'Width', 'Length'])['Cabinet ID'].transform('size')
                unique_parts = self.parts.drop_duplicates(subset=['Cabinet ID', 'Part ID', 'Width', 'Length'], keep='first').copy()
                print(unique_parts)
                unique_parts["jobInfoIDFK"] = job_info_id
                unique_parts["cabinetIDFK"] = self.parts["Cabinet ID"].map(cabinetID_dict)
                unique_parts = unique_parts.drop(columns=["Cabinet ID", "Image", "IntBandMaterial", "IntBandColor", "ExtBandMaterial", "ExtBandColor", "DoorBandMaterial", "DoorBandColor", "TextureFace", "TextureBack", "TextureEdge", "Parameters"])
                unique_parts.to_sql("CV_Parts", server_engine, if_exists="append", index=False)

                """ print(self.parts)
                self.parts["jobInfoIDFK"] = job_info_id
                self.parts["cabinetIDFK"] = self.parts["Cabinet ID"].map(cabinetID_dict)
                self.parts = self.parts.drop(columns=["Cabinet ID", "Image", "IntBandMaterial", "IntBandColor", "ExtBandMaterial", "ExtBandColor", "DoorBandMaterial", "DoorBandColor", "TextureFace", "TextureBack", "TextureEdge", "Parameters"])
                self.parts.to_sql("CV_Parts", server_engine, if_exists="append", index=False) """
                print("Finished Adding Parts")

                #Reset Tables

                self.setStatusLabel(True)
                self.retrieveBuilders()
                self.retrieveTables()
                self.resetDropDowns()
        except Exception as e:
            self.setStatusLabel(False)
            print(f"Error occurred when pushing tables: {e}")
    
    def resetDropDowns(self):
        #Change inputs and dropdowns
        self.switchBuilderWidget(False)
        self.switchPlanWidget(False)
        self.switchProjectWidget(False)
        self.switchEOWidget(False)

def test_connection(engine, name):
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print(f"[✓] Connection to {name} successful.")
    except Exception as e:
        print(f"[✗] Connection to {name} failed:", e)

if __name__ == "__main__":
    # Get the directory of the running executable
    exe_dir = os.path.dirname(os.path.abspath(__file__))  

    # Build the full path to config.ini
    config_path = os.path.join(exe_dir, "config.ini")  

    # Load the config file using the absolute path
    config = configparser.ConfigParser()
    config.read(config_path)

    prodServer = config['DEFAULT']['prodServer']
    userServer = config["DEFAULT"]['userServer']
    reportDB = config['DEFAULT']['reportDB']

    #Database connections
    server_string = f"server={prodServer};Database=EXCELCVJ;Trusted_Connection=Yes;Driver={{ODBC Driver 17 for SQL Server}}"
    server_url = URL.create("mssql+pyodbc", query={"odbc_connect": server_string})
    server_engine = create_engine(server_url)

    Server_session = sessionmaker(bind=server_engine)
    server_session = Server_session()

    report_string = f"server={userServer};Database={reportDB};Trusted_Connection=Yes;Driver={{ODBC Driver 17 for SQL Server}}"
    report_url = URL.create("mssql+pyodbc", query={"odbc_connect": report_string})
    report_engine = create_engine(report_url)

    print(report_string)
    # After creating the engines:
    test_connection(server_engine, "Production SQL Server")
    test_connection(report_engine, "Access Report DB")

    app = QApplication(sys.argv)
    window = MyWindow()
    window.show()
    sys.exit(app.exec())
