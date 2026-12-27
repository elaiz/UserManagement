import { Navigate, Route, Routes } from "react-router-dom"
import { CallbackPage } from "@/pages/CallbackPage"
import { HomePage } from "@/pages/HomePage"
import { LoginPage } from "@/pages/LoginPage"
import { OrganizationDetailPage } from "@/pages/OrganizationDetailPage"
import { OrganizationsPage } from "@/pages/OrganizationsPage"
import { PeoplePage } from "@/pages/PeoplePage"
import { PersonDetailPage } from "@/pages/PersonDetailPage"
import { UserDetailPage } from "@/pages/UserDetailPage"
import { UsersPage } from "@/pages/UsersPage"

function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/callback" element={<CallbackPage />} />
      <Route path="/users" element={<UsersPage />} />
      <Route path="/users/:id" element={<UserDetailPage />} />
      <Route path="/organizations" element={<OrganizationsPage />} />
      <Route path="/organizations/:id" element={<OrganizationDetailPage />} />
      <Route path="/people" element={<PeoplePage />} />
      <Route path="/people/:id" element={<PersonDetailPage />} />
      <Route path="/" element={<HomePage />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
