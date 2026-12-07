import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export function useBusinessProfile() {
  return useQuery({ queryKey: ["profile"], queryFn: api.getProfile });
}

export function useUnreadCount() {
  return useQuery({ queryKey: ["unread-count"], queryFn: api.getUnreadCount });
}
